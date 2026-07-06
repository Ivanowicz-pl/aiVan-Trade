from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class NormalizedTraderText:
    asset: str | None
    direction: str
    confidence: float
    actionable: bool
    ambiguity_score: float
    policy_flags: list[str]


class TraderSignalNormalizer:
    def __init__(self, allowlist: list[str]) -> None:
        self.allowlist = allowlist

    def normalize(self, text: str) -> NormalizedTraderText:
        lowered = text.lower()
        asset = self._extract_asset(text)
        direction, ambiguity = self._direction(lowered)
        policy_flags = []
        if self._has_manipulation_terms(lowered):
            policy_flags.append("manipulation_risk")
        if not asset:
            policy_flags.append("missing_asset")
        if direction == "neutral":
            policy_flags.append("missing_direction")
        actionable = bool(asset) and direction in {"bullish", "bearish"} and ambiguity <= 0.55
        confidence = 0.55 if actionable else 0.25
        if "if " in lowered or "maybe" in lowered or "could" in lowered:
            confidence -= 0.08
            policy_flags.append("conditional_or_ambiguous")
        if "not financial advice" in lowered or "nfa" in lowered:
            policy_flags.append("disclaimer")
        return NormalizedTraderText(
            asset=asset,
            direction=direction,
            confidence=max(0.1, round(confidence, 3)),
            actionable=actionable,
            ambiguity_score=round(ambiguity, 3),
            policy_flags=policy_flags,
        )

    def _extract_asset(self, text: str) -> str | None:
        tokens = set(re.findall(r"\$?([A-Za-z]{2,10})\b", text.upper()))
        for asset in self.allowlist:
            if asset in tokens:
                return asset
        return None

    def _direction(self, lowered: str) -> tuple[str, float]:
        bullish_terms = ["long", "bullish", "breakout", "buy", "accumulate", "upside", "pump"]
        bearish_terms = ["short", "bearish", "breakdown", "sell", "avoid", "dump", "downside"]
        negation_terms = ["not long", "not bullish", "would not buy", "do not buy", "not short", "would not short"]
        bullish = sum(1 for term in bullish_terms if term in lowered)
        bearish = sum(1 for term in bearish_terms if term in lowered)
        negated = any(term in lowered for term in negation_terms)
        if bullish and bearish:
            return "neutral", 0.85
        if negated:
            return "neutral", 0.75
        if bullish:
            return "bullish", 0.35
        if bearish:
            return "bearish", 0.35
        return "neutral", 1.0

    def _has_manipulation_terms(self, lowered: str) -> bool:
        return any(term in lowered for term in ["pump group", "guaranteed", "100x", "moonshot", "insider"])

