from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from packages.domain.models import now_iso


@dataclass
class ResearchItem:
    asset: str
    title: str
    url: str
    source: str
    published_at: str
    domain: str = ""
    language: str = ""
    source_country: str = ""
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchSummary:
    asset: str
    items: list[ResearchItem]
    sentiment: str
    confidence: float
    novelty: float
    source_reputation: float
    manipulation_risk: float
    evidence: list[str]
    policy_flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["items"] = [item.to_dict() for item in self.items]
        return data
