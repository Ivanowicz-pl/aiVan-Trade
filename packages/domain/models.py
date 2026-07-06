from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid4())


class AppMode(str, Enum):
    BACKTEST = "backtest"
    SHADOW = "shadow"
    PAPER = "paper"
    READ_ONLY_LIVE = "read_only_live"
    LIVE = "live"


class OrderState(str, Enum):
    PROPOSED = "proposed"
    RISK_REJECTED = "risk_rejected"
    RISK_APPROVED = "risk_approved"
    SUBMITTED = "submitted"
    ACKNOWLEDGED = "acknowledged"
    PARTIALLY_FILLED = "partially_filled"
    FILLED = "filled"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"
    RECONCILED = "reconciled"
    BLOCKED = "blocked"


class TradeAction(str, Enum):
    BUY = "buy"
    SELL = "sell"
    NO_TRADE = "no_trade"


@dataclass
class DecisionCycle:
    cycle_id: str = field(default_factory=new_id)
    mode: str = AppMode.PAPER.value
    started_at: str = field(default_factory=now_iso)
    finished_at: str | None = None
    status: str = "started"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MarketSnapshot:
    asset: str
    price_pln: float
    previous_price_pln: float
    spread_bps: float
    volume_score: float
    volatility_bps: float
    source: str = "unknown"
    is_real_data: bool = False
    timestamp: str = field(default_factory=now_iso)

    @property
    def momentum_bps(self) -> float:
        if self.previous_price_pln <= 0:
            return 0.0
        return ((self.price_pln - self.previous_price_pln) / self.previous_price_pln) * 10000

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["momentum_bps"] = self.momentum_bps
        return data


@dataclass
class Signal:
    agent_name: str
    signal_type: str
    asset: str | None
    direction: str
    strength: float
    confidence: float
    evidence: list[str]
    uncertainties: list[str] = field(default_factory=list)
    policy_flags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TradeProposal:
    cycle_id: str
    asset: str | None
    action: str
    quote_amount_pln: float
    strategy: str
    thesis: str
    evidence: list[str]
    uncertainties: list[str]
    exit_rule: str
    confidence: float
    max_slippage_bps: float
    valid_until: str
    proposal_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RiskDecision:
    proposal_id: str
    decision: str
    reason: str
    checked_limits: list[str]
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionOrder:
    cycle_id: str
    proposal_id: str
    client_order_id: str
    asset: str
    side: str
    quote_amount_pln: float
    order_type: str = "market"
    venue: str = "paper"
    state: str = OrderState.PROPOSED.value
    order_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Fill:
    order_id: str
    asset: str
    side: str
    quantity: float
    price_pln: float
    fee_pln: float
    slippage_pln: float
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Position:
    asset: str
    quantity: float = 0.0
    average_entry_pln: float = 0.0

    def market_value(self, price_pln: float) -> float:
        return self.quantity * price_pln

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PortfolioSnapshot:
    cash_pln: float
    positions_value_pln: float
    total_value_pln: float
    realized_pnl_pln: float
    unrealized_pnl_pln: float
    max_drawdown_pln: float
    created_at: str = field(default_factory=now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditEvent:
    event_type: str
    payload: dict[str, Any]
    cycle_id: str | None = None
    event_id: str = field(default_factory=new_id)
    created_at: str = field(default_factory=now_iso)
    previous_hash: str | None = None
    event_hash: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
