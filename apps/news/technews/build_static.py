from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from .config import load_settings, PROJECT_ROOT
from .db import connect, initialize
from .pipeline import crawl

def build_static(config_path: Path | str = None, run_crawl: bool = True) -> None:
    settings = load_settings(config_path) if config_path else load_settings()
    initialize(settings.db_path)
    
    # Optionally run the crawler to get latest feeds before building
    if run_crawl:
        print("Running tech news crawler...")
        crawl(settings)
        
    print("Exporting database to static files...")
    
    dest_dir = PROJECT_ROOT / "docs"
    dest_dir.mkdir(parents=True, exist_ok=True)
    
    images_dest = dest_dir / "images"
    images_dest.mkdir(parents=True, exist_ok=True)
    
    # 1. Fetch articles from SQLite database (latest 1000 articles)
    with connect(settings.db_path) as conn:
        articles = conn.execute(
            """
            SELECT source, title, url, summary, published_at, fetched_at, image_path, relevance_score, category
            FROM articles
            ORDER BY COALESCE(published_at, fetched_at) DESC
            LIMIT 1000
            """
        ).fetchall()
        
        last_run = conn.execute(
            "SELECT id, started_at, finished_at, status FROM crawl_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
        
        sources = conn.execute(
            "SELECT source, COUNT(*) AS count FROM articles GROUP BY source ORDER BY source"
        ).fetchall()
        
    # 2. Copy images to docs/images
    if settings.image_dir.exists():
        copied_count = 0
        for img in settings.image_dir.glob("*"):
            if img.is_file():
                shutil.copy2(img, images_dest / img.name)
                copied_count += 1
        print(f"Copied {copied_count} images to static folder.")
        
    # 3. Create data.json payload
    articles_list = []
    for art in articles:
        articles_list.append({
            "source": art["source"],
            "title": art["title"],
            "url": art["url"],
            "summary": art["summary"],
            "published_at": art["published_at"],
            "fetched_at": art["fetched_at"],
            "image_path": art["image_path"],
            "relevance_score": art["relevance_score"],
            "category": art["category"]
        })
        
    data = {
        "articles": articles_list,
        "sources": [{"source": s["source"], "count": s["count"]} for s in sources],
        "last_run": dict(last_run) if last_run else None,
        "generated_at": datetime.now(timezone.utc).isoformat()
    }
    
    # Write data.json
    with open(dest_dir / "data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        
    # 4. Copy style.css to docs/style.css
    src_css = PROJECT_ROOT / "technews" / "static" / "style.css"
    if src_css.exists():
        shutil.copy2(src_css, dest_dir / "style.css")
        print("Copied style.css to docs.")
        
    print(f"Build complete. Static site generated in: {dest_dir}")

if __name__ == "__main__":
    build_static()
