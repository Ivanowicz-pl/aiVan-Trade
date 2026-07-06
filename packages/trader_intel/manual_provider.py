from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from packages.domain.models import now_iso
from packages.trader_intel.models import TraderSignal
from packages.trader_intel.normalizer import TraderSignalNormalizer


class ManualTraderSignalProvider:
    def __init__(
        self,
        path: str | Path = "data/trader_intel/manual_signals.json",
        allowlist: list[str] | None = None,
        default_horizon_minutes: int = 60,
    ) -> None:
        self.path = Path(path)
        self.normalizer = TraderSignalNormalizer(allowlist or [])
        self.default_horizon_minutes = default_horizon_minutes

    def fetch(self, prices: dict[str, float]) -> list[TraderSignal]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        rows = raw.get("signals", raw if isinstance(raw, list) else [])
        signals: list[TraderSignal] = []
        for row in rows:
            signal = self._build_signal(row, prices)
            if signal:
                signals.append(signal)
        return signals

    def _build_signal(self, row: dict[str, Any], prices: dict[str, float]) -> TraderSignal | None:
        raw_text = str(row.get("raw_text") or row.get("text") or "").strip()
        trader_id = str(row.get("trader_id") or "").strip()
        if not raw_text or not trader_id:
            return None
        normalized = self.normalizer.normalize(raw_text)
        asset = str(row.get("asset") or normalized.asset or "").upper()
        if not asset or asset not in prices:
            return None
        detected_at = str(row.get("detected_at") or now_iso())
        published_at = str(row.get("published_at") or detected_at)
        signal_id = str(row.get("signal_id") or self._signal_id(trader_id, raw_text, published_at))
        return TraderSignal(
            signal_id=signal_id,
            trader_id=trader_id,
            source=str(row.get("source") or "manual_public_signals"),
            asset=asset,
            direction=str(row.get("direction") or normalized.direction),
            raw_text=raw_text,
            published_at=published_at,
            detected_at=detected_at,
            observed_price_pln=float(row.get("observed_price_pln") or prices[asset]),
            url=row.get("url"),
            confidence=float(row.get("confidence") or normalized.confidence),
            horizon_minutes=int(row.get("horizon_minutes") or self.default_horizon_minutes),
            actionable=bool(row.get("actionable", normalized.actionable)),
            ambiguity_score=float(row.get("ambiguity_score") or normalized.ambiguity_score),
            policy_flags=list(row.get("policy_flags") or normalized.policy_flags),
        )

    def _signal_id(self, trader_id: str, raw_text: str, published_at: str) -> str:
        value = f"{trader_id}|{published_at}|{raw_text}".encode("utf-8")
        return hashlib.sha256(value).hexdigest()[:24]
