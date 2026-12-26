"""Transactional storage and deterministic associative matching."""
import json
import math
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone

STATUSES = ("DORMANT", "ABSURD", "REACTIVATED", "VALIDATED", "HERESY")
SCHEMA = """
CREATE TABLE IF NOT EXISTS hypotheses (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
    tags TEXT NOT NULL, reason TEXT NOT NULL, blockers TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('DORMANT','ABSURD','REACTIVATED','VALIDATED','HERESY')),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY, body TEXT NOT NULL, tags TEXT NOT NULL,
    source TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY, hypothesis_id INTEGER NOT NULL REFERENCES hypotheses(id),
    old_status TEXT, new_status TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suggestions (
    observation_id INTEGER NOT NULL REFERENCES observations(id),
    hypothesis_id INTEGER NOT NULL REFERENCES hypotheses(id),
    score REAL NOT NULL, explanation TEXT NOT NULL,
    PRIMARY KEY (observation_id, hypothesis_id)
);
"""

def now():
    return datetime.now(timezone.utc).isoformat()

def required(value, name):
    value = value.strip()
    if not value:
        raise ValueError(f"{name} must not be empty")
    return value

def normalize(value):
    return unicodedata.normalize("NFKC", value).casefold()

def tags_of(values):
    return sorted({normalize(v.strip()) for v in values if v.strip()})

def words(value):
    return set(re.findall(r"[^\W_]+", normalize(value), flags=re.UNICODE))

def similarity(hypothesis, observation, tags):
    ht = set(json.loads(hypothesis["tags"]))
    ot = set(tags)
    shared_tags = ht & ot
    hw = words(" ".join(hypothesis[k] for k in ("title", "body", "blockers", "reason")))
    ow = words(observation)
    shared_words = hw & ow
    tag_score = len(shared_tags) / len(ht | ot) if ht | ot else 0
    text_score = len(shared_words) / len(hw | ow) if hw | ow else 0
    score = 0.7 * tag_score + 0.3 * text_score if ht and ot else text_score
    return score, {"shared_tags": sorted(shared_tags), "shared_words": sorted(shared_words),
                   "tag_jaccard": tag_score, "text_jaccard": text_score, "method": "lexical-jaccard-v1"}

class Archive:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, 1):
                raise ValueError(f"Unsupported database schema: {version}")
            db.executescript(SCHEMA + "PRAGMA user_version=1;")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def add(self, title, body, tags=(), reason="", blockers="", status="DORMANT"):
        if status not in STATUSES:
            raise ValueError("Invalid status")
        with self.connect() as db:
            cur = db.execute("INSERT INTO hypotheses(title,body,tags,reason,blockers,status,created_at) VALUES(?,?,?,?,?,?,?)",
                             (required(title, "title"), required(body, "body"), json.dumps(tags_of(tags), ensure_ascii=False),
                              reason, blockers, status, now()))
            ident = cur.lastrowid
            db.execute("INSERT INTO events(hypothesis_id,old_status,new_status,reason,created_at) VALUES(?,?,?,?,?)",
                       (ident, None, status, "Created", now()))
            return ident

    def get(self, ident):
        with self.connect() as db:
            row = db.execute("SELECT * FROM hypotheses WHERE id=?", (ident,)).fetchone()
            if row is None:
                raise ValueError(f"Hypothesis {ident} does not exist")
            return dict(row) | {"tags": json.loads(row["tags"])}

    def list(self, status=None):
        with self.connect() as db:
            rows = db.execute("SELECT * FROM hypotheses WHERE (? IS NULL OR status=?) ORDER BY id", (status,status))
            return [dict(r) | {"tags": json.loads(r["tags"])} for r in rows]

    def history(self, ident):
        self.get(ident)
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM events WHERE hypothesis_id=? ORDER BY id", (ident,))]

    def set_status(self, ident, status, reason):
        if status not in STATUSES:
            raise ValueError("Invalid status")
        reason = required(reason, "reason")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT status FROM hypotheses WHERE id=?", (ident,)).fetchone()
            if row is None:
                raise ValueError(f"Hypothesis {ident} does not exist")
            db.execute("UPDATE hypotheses SET status=? WHERE id=?", (status, ident))
            db.execute("INSERT INTO events(hypothesis_id,old_status,new_status,reason,created_at) VALUES(?,?,?,?,?)",
                       (ident, row["status"], status, reason, now()))

    def search(self, query, tags=(), threshold=0.1, limit=20):
        return self._match(query, tags, threshold, limit, dormant_only=False)

    def _match(self, query, tags, threshold, limit, dormant_only, db=None):
        if not math.isfinite(threshold) or not 0 < threshold <= 1 or limit < 1:
            raise ValueError("Threshold must be in (0,1] and limit must be positive")
        if db is None:
            with self.connect() as conn:
                return self._match(query, tags, threshold, limit, dormant_only, conn)
        sql = "SELECT * FROM hypotheses"
        if dormant_only:
            sql += " WHERE status IN ('DORMANT','ABSURD','HERESY')"
        results = []
        for h in db.execute(sql):
            score, explanation = similarity(h, query, tags_of(tags))
            if score >= threshold:
                results.append({"id": h["id"], "title": h["title"], "status": h["status"],
                                "score": score, "explanation": explanation})
        return sorted(results, key=lambda x: (-x["score"], x["id"]))[:limit]

    def observe(self, body, tags=(), source="", threshold=0.15, limit=20):
        body = required(body, "observation")
        tags = tags_of(tags)
        with self.connect() as db:
            cur = db.execute("INSERT INTO observations(body,tags,source,created_at) VALUES(?,?,?,?)",
                             (body, json.dumps(tags, ensure_ascii=False), source, now()))
            ident = cur.lastrowid
            matches = self._match(body, tags, threshold, limit, True, db)
            for match in matches:
                db.execute("INSERT INTO suggestions VALUES(?,?,?,?)", (ident, match["id"], match["score"],
                           json.dumps(match["explanation"], ensure_ascii=False)))
            return {"observation_id": ident, "suggestions": matches}

    def suggestions(self, observation_id):
        with self.connect() as db:
            if db.execute("SELECT 1 FROM observations WHERE id=?", (observation_id,)).fetchone() is None:
                raise ValueError(f"Observation {observation_id} does not exist")
            return [dict(r) | {"explanation": json.loads(r["explanation"])} for r in db.execute(
                "SELECT s.*, h.title,h.status FROM suggestions s JOIN hypotheses h ON h.id=s.hypothesis_id "
                "WHERE observation_id=? ORDER BY score DESC,hypothesis_id", (observation_id,))]
