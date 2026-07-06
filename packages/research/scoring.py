from __future__ import annotations

from collections import defaultdict

from packages.domain.models import Signal
from packages.research.models import ResearchItem, ResearchSummary


class ResearchScorer:
    def __init__(
        self,
        positive_terms: list[str],
        negative_terms: list[str],
        manipulation_terms: list[str],
        high_impact_positive_terms: list[str] | None = None,
        high_impact_negative_terms: list[str] | None = None,
        trusted_domains: dict[str, float] | None = None,
        low_quality_domains: dict[str, float] | None = None,
    ) -> None:
        self.positive_terms = [term.lower() for term in positive_terms]
        self.negative_terms = [term.lower() for term in negative_terms]
        self.manipulation_terms = [term.lower() for term in manipulation_terms]
        self.high_impact_positive_terms = [term.lower() for term in high_impact_positive_terms or []]
        self.high_impact_negative_terms = [term.lower() for term in high_impact_negative_terms or []]
        self.trusted_domains = {domain.lower(): score for domain, score in (trusted_domains or {}).items()}
        self.low_quality_domains = {domain.lower(): score for domain, score in (low_quality_domains or {}).items()}

    def summarize(self, items: list[ResearchItem]) -> list[ResearchSummary]:
        grouped: dict[str, list[ResearchItem]] = defaultdict(list)
        for item in items:
            grouped[item.asset].append(item)
        return [self._summarize_asset(asset, rows[:10]) for asset, rows in grouped.items()]

    def to_signals(self, summaries: list[ResearchSummary]) -> list[Signal]:
        signals: list[Signal] = []
        for summary in summaries:
            direction = {
                "bullish": "bullish",
                "bearish": "bearish",
                "mixed": "neutral",
                "neutral": "neutral",
            }[summary.sentiment]
            signals.append(
                Signal(
                    agent_name="Public Research Agent",
                    signal_type="public_research",
                    asset=summary.asset,
                    direction=direction,
                    strength=round(max(summary.novelty, 0.1), 3),
                    confidence=summary.confidence,
                    evidence=summary.evidence[:8],
                    uncertainties=["public web text is untrusted input", "research signal cannot directly trigger a trade"],
                    policy_flags=summary.policy_flags,
                )
            )
        return signals

    def _summarize_asset(self, asset: str, items: list[ResearchItem]) -> ResearchSummary:
        text = " ".join(item.title.lower() for item in items)
        positive = sum(text.count(term) for term in self.positive_terms)
        negative = sum(text.count(term) for term in self.negative_terms)
        manipulation_hits = sum(text.count(term) for term in self.manipulation_terms)
        high_impact_positive = sum(text.count(term) for term in self.high_impact_positive_terms)
        high_impact_negative = sum(text.count(term) for term in self.high_impact_negative_terms)
        if positive > negative:
            sentiment = "bullish"
        elif negative > positive:
            sentiment = "bearish"
        elif positive and negative:
            sentiment = "mixed"
        else:
            sentiment = "neutral"
        domains = {self._normalize_domain(item.domain or item.source) for item in items}
        source_reputation = self._source_reputation(domains)
        novelty = min(len(items) / 6, 1.0)
        manipulation_risk = min(manipulation_hits / max(len(items), 1), 1.0)
        impact_bonus = min((high_impact_positive + high_impact_negative) * 0.04, 0.16)
        confidence = min(0.32 + novelty * 0.22 + source_reputation * 0.28 + impact_bonus - manipulation_risk * 0.35, 0.88)
        evidence = [f"{item.title} ({item.domain or item.source}) {item.url}" for item in items[:5]]
        flags = ["public_web_research", "untrusted_external_text"]
        if manipulation_risk > 0:
            flags.append("manipulation_terms_detected")
        if high_impact_positive:
            flags.append("high_impact_positive_event")
        if high_impact_negative:
            flags.append("high_impact_negative_event")
        if source_reputation < 0.5:
            flags.append("low_source_reputation")
        return ResearchSummary(
            asset=asset,
            items=items,
            sentiment=sentiment,
            confidence=round(max(confidence, 0.05), 3),
            novelty=round(novelty, 3),
            source_reputation=round(source_reputation, 3),
            manipulation_risk=round(manipulation_risk, 3),
            evidence=evidence,
            policy_flags=flags,
        )

    def _normalize_domain(self, domain: str) -> str:
        value = domain.lower().strip()
        return value[4:] if value.startswith("www.") else value

    def _source_reputation(self, domains: set[str]) -> float:
        if not domains:
            return 0.35
        scores = []
        for domain in domains:
            if domain in self.trusted_domains:
                scores.append(self.trusted_domains[domain])
            elif domain in self.low_quality_domains:
                scores.append(self.low_quality_domains[domain])
            else:
                scores.append(0.55)
        diversity_bonus = min(len(domains) * 0.03, 0.12)
        return round(min((sum(scores) / len(scores)) + diversity_bonus, 0.95), 3)
