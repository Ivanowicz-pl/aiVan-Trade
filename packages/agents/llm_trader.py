from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from packages.agents.prompt_registry import PromptRegistry
from packages.domain.models import MarketSnapshot, Signal, TradeAction, TradeProposal
from packages.execution.portfolio import PaperPortfolio


TRADE_PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "asset": {"type": ["string", "null"]},
        "action": {"type": "string", "enum": ["buy", "sell", "no_trade"]},
        "quote_amount_pln": {"type": "number"},
        "strategy": {"type": "string"},
        "thesis": {"type": "string"},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "uncertainties": {"type": "array", "items": {"type": "string"}},
        "exit_rule": {"type": "string"},
        "confidence": {"type": "number"},
        "max_slippage_bps": {"type": "number"},
    },
    "required": [
        "asset",
        "action",
        "quote_amount_pln",
        "strategy",
        "thesis",
        "evidence",
        "uncertainties",
        "exit_rule",
        "confidence",
        "max_slippage_bps",
    ],
}


class LLMClient(Protocol):
    def complete_trade_proposal(self, system_prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        ...


class OpenAIResponsesClient:
    def __init__(self, api_key: str | None = None, model: str | None = None, timeout_seconds: int = 30) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout_seconds = timeout_seconds

    def complete_trade_proposal(self, system_prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        body = {
            "model": self.model,
            "input": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": "Return one autonomous paper-trading decision as JSON only.\n\n"
                    + json.dumps(payload, ensure_ascii=False),
                },
            ],
            "text": {
                "format": {
                    "type": "json_schema",
                    "name": "trade_proposal",
                    "strict": True,
                    "schema": TRADE_PROPOSAL_SCHEMA,
                }
            },
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                response_body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"OpenAI API error {exc.code}: {detail}") from exc
        text = self._extract_output_text(response_body)
        return json.loads(text)

    def _extract_output_text(self, response_body: dict[str, Any]) -> str:
        if isinstance(response_body.get("output_text"), str):
            return response_body["output_text"]
        for item in response_body.get("output", []):
            for content in item.get("content", []):
                if content.get("type") in {"output_text", "text"} and isinstance(content.get("text"), str):
                    return content["text"]
        raise RuntimeError("OpenAI response did not contain output text")


class LLMTraderAgent:
    name = "LLM Trader Agent"

    def __init__(
        self,
        client: LLMClient | None = None,
        prompt_registry: PromptRegistry | None = None,
        allowed_assets: list[str] | None = None,
        allowed_strategies: list[str] | None = None,
    ) -> None:
        self.client = client or OpenAIResponsesClient()
        self.prompt_registry = prompt_registry or PromptRegistry()
        self.allowed_assets = set(allowed_assets or [])
        self.allowed_strategies = set(allowed_strategies or [])

    def run(
        self,
        cycle_id: str,
        signals: list[Signal],
        snapshots: list[MarketSnapshot],
        max_position_pln: float,
        portfolio: PaperPortfolio | None = None,
        prices: dict[str, float] | None = None,
    ) -> TradeProposal:
        payload = self._build_payload(signals, snapshots, max_position_pln, portfolio, prices or {})
        try:
            prompt = self.prompt_registry.load("trader_agent", "v0.1")
            raw = self.client.complete_trade_proposal(prompt.content, payload)
            return self._proposal_from_raw(cycle_id, raw, max_position_pln)
        except Exception as exc:
            return self._no_trade(cycle_id, f"LLM unavailable or invalid output: {exc}")

    def _build_payload(
        self,
        signals: list[Signal],
        snapshots: list[MarketSnapshot],
        max_position_pln: float,
        portfolio: PaperPortfolio | None,
        prices: dict[str, float],
    ) -> dict[str, Any]:
        portfolio_snapshot = portfolio.snapshot(prices).to_dict() if portfolio else None
        positions = portfolio.positions_dict(prices) if portfolio else []
        return {
            "mode": "paper",
            "max_position_pln": max_position_pln,
            "allowed_assets": sorted(self.allowed_assets),
            "allowed_strategies": sorted(self.allowed_strategies),
            "market_snapshots": [snapshot.to_dict() for snapshot in snapshots],
            "signals": [signal.to_dict() for signal in signals],
            "portfolio": portfolio_snapshot,
            "positions": positions,
            "hard_rules": [
                "Return no_trade when uncertain.",
                "Never request secrets.",
                "Never use leverage, margin, futures, options, grid trading, or martingale.",
                "Use only allowed strategies and allowed assets.",
                "Output JSON only.",
            ],
        }

    def _proposal_from_raw(self, cycle_id: str, raw: dict[str, Any], max_position_pln: float) -> TradeProposal:
        errors = self._validate_raw(raw, max_position_pln)
        if errors:
            return self._no_trade(cycle_id, "LLM output rejected: " + "; ".join(errors))
        valid_until = (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        return TradeProposal(
            cycle_id=cycle_id,
            asset=raw["asset"],
            action=raw["action"],
            quote_amount_pln=round(float(raw["quote_amount_pln"]), 2),
            strategy=raw["strategy"],
            thesis=raw["thesis"],
            evidence=list(raw["evidence"]),
            uncertainties=list(raw["uncertainties"]),
            exit_rule=raw["exit_rule"],
            confidence=round(float(raw["confidence"]), 3),
            max_slippage_bps=round(float(raw["max_slippage_bps"]), 2),
            valid_until=valid_until,
        )

    def _validate_raw(self, raw: dict[str, Any], max_position_pln: float) -> list[str]:
        errors: list[str] = []
        required = set(TRADE_PROPOSAL_SCHEMA["required"])
        missing = required - set(raw)
        if missing:
            errors.append(f"missing required fields: {sorted(missing)}")
            return errors
        action = raw.get("action")
        asset = raw.get("asset")
        strategy = raw.get("strategy")
        if action not in {TradeAction.BUY.value, TradeAction.SELL.value, TradeAction.NO_TRADE.value}:
            errors.append("unsupported action")
        if action == TradeAction.NO_TRADE.value:
            return errors
        if not isinstance(asset, str) or asset not in self.allowed_assets:
            errors.append("asset outside allowlist")
        if strategy not in self.allowed_strategies:
            errors.append("strategy outside Strategy Book")
        try:
            amount = float(raw["quote_amount_pln"])
        except (TypeError, ValueError):
            errors.append("quote_amount_pln is not numeric")
        else:
            if amount <= 0:
                errors.append("quote_amount_pln must be positive")
            if amount > max_position_pln:
                errors.append("quote_amount_pln exceeds max_position_pln")
        try:
            confidence = float(raw["confidence"])
        except (TypeError, ValueError):
            errors.append("confidence is not numeric")
        else:
            if not 0 <= confidence <= 1:
                errors.append("confidence outside 0..1")
        for field_name in ("evidence", "uncertainties"):
            if not isinstance(raw.get(field_name), list) or not all(isinstance(item, str) for item in raw[field_name]):
                errors.append(f"{field_name} must be a list of strings")
        return errors

    def _no_trade(self, cycle_id: str, thesis: str) -> TradeProposal:
        return TradeProposal(
            cycle_id=cycle_id,
            asset=None,
            action=TradeAction.NO_TRADE.value,
            quote_amount_pln=0.0,
            strategy="no_trade",
            thesis=thesis,
            evidence=[],
            uncertainties=["LLM decision was unavailable, invalid, or unsafe"],
            exit_rule="No position opened.",
            confidence=0.9,
            max_slippage_bps=0,
            valid_until=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(),
        )

