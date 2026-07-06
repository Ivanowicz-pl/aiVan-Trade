from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from packages.domain.models import new_id, now_iso


@dataclass
class TraderProfile:
    trader_id: str
    display_name: str
    source: str
    url: str | None = None
    trust_score: float = 0.0
    tags: list[str] = field(default_factory=list)
    policy_flags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TraderSignal:
    trader_id: str
    source: str
    asset: str
    direction: str
    raw_text: str
    published_at: str
    detected_at: str
    observed_price_pln: float
    url: str | None = None
    confidence: float = 0.35
    horizon_minutes: int = 60
    actionable: bool = False
    ambiguity_score: float = 1.0
    policy_flags: list[str] = field(default_factory=list)
    signal_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TraderSignalOutcome:
    signal_id: str
    trader_id: str
    asset: str
    direction: str
    horizon_minutes: int
    start_price_pln: float
    end_price_pln: float
    move_bps: float
    net_move_bps: float
    correct: bool
    detected_at: str
    evaluated_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TraderScore:
    trader_id: str
    signals_count: int
    completed_count: int
    directional_accuracy: float | None
    avg_net_move_bps: float | None
    profit_factor: float | None
    sample_quality: str
    final_score: float
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

