from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class MockMepedAdapter:
    def __init__(self, articles_dir: str | Path) -> None:
        self.articles_dir = Path(articles_dir)

    def list_articles(self) -> list[dict[str, Any]]:
        articles: list[dict[str, Any]] = []
        for path in sorted(self.articles_dir.glob("*.json")):
            with path.open("r", encoding="utf-8-sig") as file:
                article = json.load(file)
            article["_file_name"] = path.name
            articles.append(article)
        return articles
