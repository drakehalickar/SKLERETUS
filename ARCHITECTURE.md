# Architecture — v0.1

## Scope and trust boundary

A standalone, offline, single-user research notebook. The system proposes links between new observations and archived hypotheses; only an explicit user command changes hypothesis status. Input texts are data, never executable instructions. No connection to external services is required.

## Components

```mermaid
flowchart TD
    CLI[CLI] --> Archive[Archive API]
    Archive --> DB[(SQLite)]
    Archive --> Match[Lexical matcher]
    Match --> Results[Ranked candidates and explanations]
    Results --> DB
    Results --> Review[Human review]
    Review --> CLI
```

## Persistence

| Table | Contents |
| --- | --- |
| hypotheses | ID, title, body, tags, pause reason, blockers, current status, UTC creation time |
| observations | ID, text, tags, user-supplied source, UTC creation time |
| suggestions | Observation/hypothesis pair, score, serialized explanation |
| events | Hypothesis ID, previous/current status, reason, UTC time |

Observation and suggestion insertion is transactional. Status updates and corresponding history events are transactional. Foreign keys are enabled on each connection. SQLite user_version is 1; unsupported versions are rejected. The database is local plaintext, and history is application-level rather than cryptographically immutable. Back up using SQLite's backup API or copy the closed database.

## Reactivation

1. Normalize Unicode with NFKC and casefold; tokenize text into Unicode word tokens.
2. Compare observation tags and words against hypothesis tags and words. Title, body, blockers and pause reason participate.
3. Compute Jaccard overlap for each feature family (intersection divided by union, or zero when both sets are empty).
4. With tags on both sides, score = 0.7 × tag overlap + 0.3 × word overlap. Otherwise, score = word overlap.
5. Filter by threshold; sort descending score then ascending ID; retain the requested limit.
6. For observations, consider only DORMANT, ABSURD and HERESY; persist suggestions with explanation. Search spans all statuses and does not persist results.
7. A reviewer may explicitly change a hypothesis status and record the reason.

Scores are lexical signals, not calibrated confidence or confirmation. No background loop, automatic promotion, or claims of truth. No stopword removal, stemming or synonym support in v0.1. The scan is linear in archive size and intended for small notebooks.

## Extension points (not yet implemented)

A future matcher interface should return a score, method/version, evidence references and optional explanation. Candidate generators might use SQLite FTS, local embeddings or explicitly configured external embeddings. New matchers should be evaluated on relevance, false positives and missed links before enabling them. An embedding service, if used, is optional and should never receive data without user's authorization.

Future migrations should be explicit and backed up; ingestion and review must stay independently testable. Contradictory hypotheses can coexist. Similarity does not resolve contradictions or authorize any action.
