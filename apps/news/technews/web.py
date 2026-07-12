from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .config import Settings
from .db import connect, initialize


def create_app(settings: Settings) -> Flask:
    app = Flask(__name__)
    initialize(settings.db_path)
    try:
        local_zone = ZoneInfo(settings.timezone_name)
    except ZoneInfoNotFoundError:
        local_zone = timezone.utc

    @app.template_filter("localtime")
    def localtime(value: str | None) -> str:
        if not value:
            return "Không rõ thời gian"
        try:
            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(local_zone).strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return value

    @app.get("/")
    def index():
        page = max(request.args.get("page", 1, type=int), 1)
        per_page = 24
        source = request.args.get("source", "").strip()
        query = request.args.get("q", "").strip()
        no_image = request.args.get("no_image", "0") == "1"
        unverified = request.args.get("unverified", "0") == "1"

        clauses: list[str] = []
        params: list[object] = []
        if source:
            clauses.append("source = ?")
            params.append(source)
        if query:
            clauses.append("(title LIKE ? OR summary LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
        if no_image:
            clauses.append("image_path IS NOT NULL AND image_path != ''")
        if unverified:
            # Filter out if evaluated score is low (less than 3)
            clauses.append("(relevance_score IS NULL OR relevance_score >= 3)")

        where = " WHERE " + " AND ".join(clauses) if clauses else ""

        with connect(settings.db_path) as connection:
            total = connection.execute(f"SELECT COUNT(*) FROM articles{where}", params).fetchone()[0]
            articles = connection.execute(
                f"""
                SELECT * FROM articles{where}
                ORDER BY COALESCE(published_at, fetched_at) DESC
                LIMIT ? OFFSET ?
                """,
                [*params, per_page, (page - 1) * per_page],
            ).fetchall()
            
            # Fetch top 5 highlights of the day (highest relevance or latest tech)
            highlights = connection.execute(
                """
                SELECT * FROM articles
                ORDER BY CASE WHEN relevance_score IS NOT NULL THEN relevance_score ELSE 0 END DESC,
                         COALESCE(published_at, fetched_at) DESC
                LIMIT 5
                """
            ).fetchall()

            sources = connection.execute(
                "SELECT source, COUNT(*) AS count FROM articles GROUP BY source ORDER BY source"
            ).fetchall()
            last_run = connection.execute("SELECT * FROM crawl_runs ORDER BY id DESC LIMIT 1").fetchone()

        return render_template(
            "index.html",
            articles=articles,
            highlights=highlights,
            sources=sources,
            last_run=last_run,
            total=total,
            page=page,
            pages=max(1, math.ceil(total / per_page)),
            selected_source=source,
            query=query,
            no_image=no_image,
            unverified=unverified,
        )

    @app.get("/images/<path:filename>")
    def image(filename: str):
        if Path(filename).name != filename:
            abort(404)
        return send_from_directory(settings.image_dir, filename, max_age=86400)

    @app.get("/health")
    def health():
        with connect(settings.db_path) as connection:
            count = connection.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
            last_run = connection.execute(
                "SELECT status, finished_at FROM crawl_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return jsonify(
            status="ok",
            articles=count,
            last_run=dict(last_run) if last_run else None,
        )

    return app
