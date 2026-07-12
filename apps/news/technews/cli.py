from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .config import DEFAULT_CONFIG_PATH, load_settings
from .db import connect, initialize
from .pipeline import crawl
from .web import create_app


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local technology-news collector")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH), help="Path to sources.json")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("init", help="Create database and storage directories")
    subparsers.add_parser("crawl", help="Fetch all enabled RSS sources once")
    subparsers.add_parser("stats", help="Show local database statistics")
    serve = subparsers.add_parser("serve", help="Start the local dashboard")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", default=5000, type=int)
    serve.add_argument("--debug", action="store_true")
    
    build = subparsers.add_parser("build", help="Export SQLite data to static files for GitHub Pages")
    build.add_argument("--no-crawl", action="store_true", help="Skip running the crawler before building")
    return parser


def _configure_logging() -> None:
    log_dir = Path(__file__).resolve().parent.parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "crawler.log", encoding="utf-8"),
        ],
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = load_settings(args.config)
    _configure_logging()

    if args.command == "init":
        initialize(settings.db_path)
        settings.image_dir.mkdir(parents=True, exist_ok=True)
        print(f"Database: {settings.db_path}")
        print(f"Images:   {settings.image_dir}")
        return 0

    if args.command == "crawl":
        result = crawl(settings)
        print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))
        return 0 if result.status in {"success", "partial"} else 1

    if args.command == "stats":
        initialize(settings.db_path)
        with connect(settings.db_path) as connection:
            counts = {
                "articles": connection.execute("SELECT COUNT(*) FROM articles").fetchone()[0],
                "images": connection.execute("SELECT COUNT(*) FROM articles WHERE image_path IS NOT NULL").fetchone()[0],
                "runs": connection.execute("SELECT COUNT(*) FROM crawl_runs").fetchone()[0],
            }
            counts["by_source"] = {
                row["source"]: row["count"]
                for row in connection.execute(
                    "SELECT source, COUNT(*) AS count FROM articles GROUP BY source ORDER BY source"
                )
            }
        print(json.dumps(counts, ensure_ascii=False, indent=2))
        return 0

    if args.command == "serve":
        create_app(settings).run(host=args.host, port=args.port, debug=args.debug)
        return 0

    if args.command == "build":
        from .build_static import build_static
        build_static(args.config, run_crawl=not args.no_crawl)
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())

