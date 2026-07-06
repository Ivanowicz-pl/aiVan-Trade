from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class TraderSourceRegistry:
    def __init__(self, path: str | Path = "config/trader_sources.json") -> None:
        self.path = Path(path)
        self.raw = json.loads(self.path.read_text(encoding="utf-8"))
        self.policy = self.raw.get("policy", {})
        self.sources = self.raw.get("sources", [])

    def public_sources(self) -> list[dict[str, Any]]:
        return [
            source
            for source in self.sources
            if source.get("public_access", False) and source.get("status") in {"enabled", "manual"}
        ]

    def summary(self) -> dict[str, Any]:
        return {
            "policy": self.policy,
            "sources": self.sources,
            "public_sources": self.public_sources(),
        }
