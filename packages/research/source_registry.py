from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ResearchSource:
    tier: str
    name: str
    status: str
    type: str
    requires_key: bool
    weight: float
    url: str | None
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class ResearchSourceRegistry:
    def __init__(self, path: str | Path = "config/research_sources.json") -> None:
        self.path = Path(path)
        with self.path.open("r", encoding="utf-8") as handle:
            self.raw = json.load(handle)
        self.policy = self.raw.get("policy", {})
        self.source_tiers = self.raw.get("source_tiers", {})

    def sources(self, include_disabled: bool = False) -> list[ResearchSource]:
        rows: list[ResearchSource] = []
        for tier_name, tier in self.source_tiers.items():
            weight = float(tier.get("weight", 0))
            for source in tier.get("sources", []):
                status = source.get("status", "disabled")
                if not include_disabled and status in {"disabled", "blocked"}:
                    continue
                rows.append(
                    ResearchSource(
                        tier=tier_name,
                        name=source["name"],
                        status=status,
                        type=source.get("type", "unknown"),
                        requires_key=bool(source.get("requires_key", False)),
                        weight=weight,
                        url=source.get("url"),
                        notes=source.get("notes", ""),
                    )
                )
        return rows

    def active_or_planned_sources(self) -> list[ResearchSource]:
        return [source for source in self.sources(include_disabled=False) if source.status in {"enabled", "planned"}]

    def signal_schema(self) -> dict[str, Any]:
        return self.raw.get("signal_schema", {})

    def prediction_features(self) -> list[str]:
        return list(self.raw.get("prediction_features", []))

    def blocked_behaviors(self) -> list[str]:
        return list(self.raw.get("blocked_behaviors", []))
