# SKLERETUS

*Absurd today. A breakthrough tomorrow.*

SKLERETUS is a local-first archive for hypotheses, abandoned experiments, and ideas waiting for new evidence. It matches incoming observations to dormant ideas and explains why they may deserve another look.

This is an experimental MVP, not a scientific validation engine. Similarity is a retrieval signal, not truth.

## Quick start

Python 3.10+; no third-party runtime dependencies. From the repository root:

```sh
python -m skleretus init
python -m skleretus add "Ceramic heat storage" "Store heat in ceramic blocks" --tag ceramic --tag heat --reason "No measurements" --blockers "thermal conductivity"
python -m skleretus observe "New ceramic conductivity measurements" --tag ceramic --tag heat --source "Lab notebook"
python -m skleretus suggestions 1
python -m skleretus status 1 REACTIVATED --reason "Review new measurements"
python -m skleretus history 1
```

All successful commands emit JSON. Use `--db PATH` before the subcommand to select a different database. The default `skleretus.sqlite3` is created in the current directory. Keep that file private if it contains private research.

## Commands

| Command | Purpose |
| --- | --- |
| init | Initialize database |
| add TITLE BODY | Archive an idea with tags, blockers and reason |
| list [--status STATUS] | List hypotheses |
| show ID | Inspect a hypothesis |
| search TEXT | Rank archived hypotheses by lexical association |
| observe TEXT | Store an observation and persistent reactivation suggestions |
| suggestions ID | Retrieve suggestions for observation ID |
| status ID STATUS --reason REASON | Record a human-selected status |
| history ID | Inspect status history |

Both search and observe accept repeated `--tag`, `--threshold` (0 < value <= 1) and `--limit`. See `python -m skleretus COMMAND --help`.

Statuses: DORMANT (paused), ABSURD (speculative), HERESY (conflicts with existing knowledge), REACTIVATED (reopened), VALIDATED (reviewed and explicitly marked by a user). None of these labels constitutes scientific proof.

## What is implemented

- SQLite storage with parameterized SQL and status history.
- Unicode-normalized tags and lexical overlap scoring.
- Persistent observations, ranked suggestions, and match explanations.
- Manual status transitions; no autonomous acceptance or external calls.

## Limitations and roadmap

MVP matching is lexical, not neural semantic search. It scans candidates and can miss synonyms or return coincidental matches. Scores are heuristic and not probabilities. No multi-user access control, encryption, or tamper-resistant audit log is provided. Future work: optional embedding adapters, indexed candidate retrieval, export/import, and evaluation against labeled examples.

Read [ARCHITECTURE.md](ARCHITECTURE.md) for the design and data model.

## Tests

```sh
python -m unittest discover -s tests -v
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
