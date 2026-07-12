from pathlib import Path

from technews.config import Settings, Source
from technews.web import create_app


def test_empty_dashboard_and_health(tmp_path: Path) -> None:
    settings = Settings(
        sources=(Source("Example", "https://example.com/rss"),),
        db_path=tmp_path / "news.db",
        image_dir=tmp_path / "images",
    )
    app = create_app(settings)
    app.config.update(TESTING=True)

    client = app.test_client()
    page = client.get("/")
    health = client.get("/health")

    assert page.status_code == 200
    assert "Chưa có dữ liệu".encode() in page.data
    assert health.status_code == 200
    assert health.get_json()["articles"] == 0

