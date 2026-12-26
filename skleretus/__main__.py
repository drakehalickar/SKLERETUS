"""Command-line entry point."""
import argparse
import json
import sqlite3
import sys
from .core import Archive, STATUSES

def main(argv=None):
    p = argparse.ArgumentParser(prog="skleretus", description="Archive and rediscover dormant hypotheses.")
    p.add_argument("--db", default="skleretus.sqlite3", help="SQLite database path")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    a = sub.add_parser("add")
    a.add_argument("title")
    a.add_argument("body")
    a.add_argument("--tag", action="append", default=[])
    a.add_argument("--reason", default="")
    a.add_argument("--blockers", default="")
    a.add_argument("--status", choices=STATUSES, default="DORMANT")
    l = sub.add_parser("list")
    l.add_argument("--status", choices=STATUSES)
    for command in ("show", "history", "suggestions"):
        sub.add_parser(command).add_argument("id", type=int)
    s = sub.add_parser("status")
    s.add_argument("id", type=int)
    s.add_argument("status", choices=STATUSES)
    s.add_argument("--reason", required=True)
    for command, default in (("search", 0.1), ("observe", 0.15)):
        q = sub.add_parser(command)
        q.add_argument("text")
        q.add_argument("--tag", action="append", default=[])
        q.add_argument("--threshold", type=float, default=default)
        q.add_argument("--limit", type=int, default=20)
        if command == "observe":
            q.add_argument("--source", default="")
    args = p.parse_args(argv)
    try:
        archive = Archive(args.db)
        match args.command:
            case "init": result = {"database": args.db, "schema": 1}
            case "add": result = {"id": archive.add(args.title,args.body,args.tag,args.reason,args.blockers,args.status)}
            case "list": result = archive.list(args.status)
            case "show": result = archive.get(args.id)
            case "history": result = archive.history(args.id)
            case "status":
                archive.set_status(args.id,args.status,args.reason)
                result = archive.get(args.id)
            case "search": result = archive.search(args.text,args.tag,args.threshold,args.limit)
            case "observe": result = archive.observe(args.text,args.tag,args.source,args.threshold,args.limit)
            case "suggestions": result = archive.suggestions(args.id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
