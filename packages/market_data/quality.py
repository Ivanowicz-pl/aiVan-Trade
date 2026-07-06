from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

from packages.domain.models import MarketSnapshot


@dataclass
class DataQualityIssue:
    severity: str
    code: str
    message: str
    asset: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataQualityReport:
    status: str
    issues: list[DataQualityIssue] = field(default_factory=list)
    checked_assets: int = 0

    @property
    def blocks_trading(self) -> bool:
        return self.status == "blocked"

    @property
    def blocked_assets(self) -> list[str]:
        return sorted({issue.asset for issue in self.issues if issue.severity == "critical" and issue.asset})

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "checked_assets": self.checked_assets,
            "issues": [issue.to_dict() for issue in self.issues],
            "blocks_trading": self.blocks_trading,
            "blocked_assets": self.blocked_assets,
        }


class MarketDataQualityChecker:
    def __init__(
        self,
        max_snapshot_age_seconds: int = 15 * 60,
        max_spread_bps: float = 250.0,
        max_abs_momentum_bps: float = 3000.0,
        min_volume_score: float = 0.01,
    ) -> None:
        self.max_snapshot_age_seconds = max_snapshot_age_seconds
        self.max_spread_bps = max_spread_bps
        self.max_abs_momentum_bps = max_abs_momentum_bps
        self.min_volume_score = min_volume_score

    def check(self, snapshots: list[MarketSnapshot]) -> DataQualityReport:
        issues: list[DataQualityIssue] = []
        if not snapshots:
            issues.append(DataQualityIssue("critical", "no_snapshots", "Market data provider returned no snapshots."))
            return DataQualityReport("blocked", issues, 0)

        seen_assets: set[str] = set()
        for snapshot in snapshots:
            issues.extend(self._check_snapshot(snapshot, seen_assets))
            seen_assets.add(snapshot.asset)

        critical_global = any(issue.severity == "critical" and not issue.asset for issue in issues)
        blocked_assets = {issue.asset for issue in issues if issue.severity == "critical" and issue.asset}
        usable_assets = {snapshot.asset for snapshot in snapshots if snapshot.asset} - blocked_assets
        status = "ok"
        if critical_global or not usable_assets:
            status = "blocked"
        elif any(issue.severity == "critical" for issue in issues):
            status = "warn"
        elif issues:
            status = "warn"
        return DataQualityReport(status, issues, len(snapshots))

    def filter_usable(self, snapshots: list[MarketSnapshot], report: DataQualityReport) -> list[MarketSnapshot]:
        blocked = set(report.blocked_assets)
        return [snapshot for snapshot in snapshots if snapshot.asset not in blocked]

    def _check_snapshot(self, snapshot: MarketSnapshot, seen_assets: set[str]) -> list[DataQualityIssue]:
        issues: list[DataQualityIssue] = []
        asset = snapshot.asset
        if asset in seen_assets:
            issues.append(DataQualityIssue("critical", "duplicate_asset", f"Duplicate market snapshot for {asset}.", asset))
        if not asset:
            issues.append(DataQualityIssue("critical", "missing_asset", "Market snapshot has no asset symbol.", asset))
        if snapshot.price_pln <= 0:
            issues.append(DataQualityIssue("critical", "invalid_price", f"{asset} price must be positive.", asset))
        if snapshot.previous_price_pln <= 0:
            issues.append(DataQualityIssue("critical", "invalid_previous_price", f"{asset} previous price must be positive.", asset))
        if snapshot.spread_bps < 0:
            issues.append(DataQualityIssue("critical", "negative_spread", f"{asset} spread cannot be negative.", asset))
        if snapshot.spread_bps > self.max_spread_bps:
            issues.append(DataQualityIssue("critical", "excessive_spread", f"{asset} spread is too high: {snapshot.spread_bps} bps.", asset))
        if snapshot.volume_score < self.min_volume_score:
            issues.append(DataQualityIssue("critical", "low_volume", f"{asset} volume score is too low: {snapshot.volume_score}.", asset))
        if abs(snapshot.momentum_bps) > self.max_abs_momentum_bps:
            issues.append(DataQualityIssue("critical", "extreme_jump", f"{asset} price jump is extreme: {snapshot.momentum_bps:.2f} bps.", asset))

        age_seconds = self._snapshot_age_seconds(snapshot.timestamp)
        if age_seconds is None:
            issues.append(DataQualityIssue("warning", "unparseable_timestamp", f"{asset} timestamp could not be parsed.", asset))
        elif age_seconds > self.max_snapshot_age_seconds:
            issues.append(DataQualityIssue("critical", "stale_data", f"{asset} snapshot is stale: {age_seconds:.0f} seconds old.", asset))
        elif age_seconds < -60:
            issues.append(DataQualityIssue("warning", "future_timestamp", f"{asset} snapshot timestamp is in the future.", asset))
        return issues

    def _snapshot_age_seconds(self, timestamp: str) -> float | None:
        try:
            normalized = timestamp.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - parsed.astimezone(timezone.utc)).total_seconds()
        except (TypeError, ValueError):
            return None
