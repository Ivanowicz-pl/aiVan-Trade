from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from packages.domain.models import now_iso
from packages.execution.portfolio import PaperPortfolio


class SQLiteStateStore:
    def __init__(self, path: str | Path = "data/state.db") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def _connection(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _init_schema(self) -> None:
        with self._connection() as connection:
            connection.executescript(
                """
                create table if not exists cycle_results (
                    cycle_id text primary key,
                    mode text not null,
                    status text not null,
                    started_at text not null,
                    finished_at text,
                    payload_json text not null
                );
                create table if not exists portfolio_states (
                    id integer primary key autoincrement,
                    created_at text not null,
                    payload_json text not null
                );
                create table if not exists risk_decisions (
                    proposal_id text primary key,
                    cycle_id text,
                    decision text not null,
                    reason text not null,
                    payload_json text not null
                );
                create table if not exists orders (
                    order_id text primary key,
                    cycle_id text,
                    proposal_id text,
                    asset text,
                    side text,
                    state text,
                    payload_json text not null
                );
                create table if not exists fills (
                    fill_id integer primary key autoincrement,
                    order_id text,
                    asset text,
                    side text,
                    payload_json text not null
                );
                create table if not exists research_items (
                    id integer primary key autoincrement,
                    cycle_id text,
                    asset text,
                    source text,
                    url text,
                    payload_json text not null
                );
                create table if not exists runner_status (
                    runner_id text primary key,
                    status text not null,
                    heartbeat_at text not null,
                    payload_json text not null
                );
                create table if not exists learning_notes (
                    id integer primary key autoincrement,
                    cycle_id text,
                    created_at text not null,
                    payload_json text not null
                );
                create table if not exists alerts (
                    id integer primary key autoincrement,
                    cycle_id text,
                    severity text not null,
                    code text not null,
                    created_at text not null,
                    payload_json text not null
                );
                create table if not exists trader_signals (
                    signal_id text primary key,
                    trader_id text not null,
                    asset text,
                    direction text,
                    detected_at text not null,
                    actionable integer not null,
                    payload_json text not null
                );
                create table if not exists trader_signal_outcomes (
                    signal_id text primary key,
                    trader_id text not null,
                    asset text,
                    evaluated_at text not null,
                    correct integer not null,
                    payload_json text not null
                );
                create table if not exists trader_scores (
                    trader_id text primary key,
                    updated_at text not null,
                    payload_json text not null
                );
                create table if not exists opportunity_candidates (
                    id integer primary key autoincrement,
                    cycle_id text not null,
                    asset text not null,
                    created_cycle_index integer not null,
                    selected integer not null,
                    would_trade integer not null,
                    payload_json text not null
                );
                create table if not exists opportunity_outcomes (
                    id integer primary key autoincrement,
                    cycle_id text not null,
                    asset text not null,
                    evaluated_cycle_index integer not null,
                    missed_opportunity integer not null,
                    payload_json text not null,
                    unique(cycle_id, asset)
                );
                """
            )

    def save_cycle_result(self, result: dict[str, Any], portfolio: PaperPortfolio) -> None:
        cycle = result["cycle"]
        risk = result["risk_decision"]
        order = result.get("order")
        fill = result.get("fill")
        with self._connection() as connection:
            connection.execute(
                """
                insert or replace into cycle_results
                (cycle_id, mode, status, started_at, finished_at, payload_json)
                values (?, ?, ?, ?, ?, ?)
                """,
                (
                    cycle["cycle_id"],
                    result["mode"],
                    cycle["status"],
                    cycle["started_at"],
                    cycle.get("finished_at"),
                    json.dumps(result, ensure_ascii=False),
                ),
            )
            connection.execute(
                """
                insert or replace into risk_decisions
                (proposal_id, cycle_id, decision, reason, payload_json)
                values (?, ?, ?, ?, ?)
                """,
                (
                    risk["proposal_id"],
                    cycle["cycle_id"],
                    risk["decision"],
                    risk["reason"],
                    json.dumps(risk, ensure_ascii=False),
                ),
            )
            if order:
                connection.execute(
                    """
                    insert or replace into orders
                    (order_id, cycle_id, proposal_id, asset, side, state, payload_json)
                    values (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order["order_id"],
                        order["cycle_id"],
                        order["proposal_id"],
                        order["asset"],
                        order["side"],
                        order["state"],
                        json.dumps(order, ensure_ascii=False),
                    ),
                )
            if fill:
                connection.execute(
                    """
                    insert into fills (order_id, asset, side, payload_json)
                    values (?, ?, ?, ?)
                    """,
                    (fill["order_id"], fill["asset"], fill["side"], json.dumps(fill, ensure_ascii=False)),
                )
            for item in result.get("research_items", []):
                connection.execute(
                    """
                    insert into research_items (cycle_id, asset, source, url, payload_json)
                    values (?, ?, ?, ?, ?)
                    """,
                    (
                        cycle["cycle_id"],
                        item.get("asset"),
                        item.get("source"),
                        item.get("url"),
                        json.dumps(item, ensure_ascii=False),
                    ),
                )
            self._save_portfolio_state(connection, portfolio)

    def _save_portfolio_state(self, connection: sqlite3.Connection, portfolio: PaperPortfolio) -> None:
        connection.execute(
            "insert into portfolio_states (created_at, payload_json) values (?, ?)",
            (now_iso(), json.dumps(portfolio.to_state(), ensure_ascii=False)),
        )

    def load_latest_portfolio(self) -> PaperPortfolio | None:
        with self._connection() as connection:
            row = connection.execute("select payload_json from portfolio_states order by id desc limit 1").fetchone()
        if not row:
            return None
        return PaperPortfolio.from_state(json.loads(row["payload_json"]))

    def load_recent_cycles(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from cycle_results order by started_at desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in reversed(rows)]

    def counts(self) -> dict[str, int]:
        tables = [
            "cycle_results",
            "portfolio_states",
            "risk_decisions",
            "orders",
            "fills",
            "research_items",
            "runner_status",
            "learning_notes",
            "alerts",
            "trader_signals",
            "trader_signal_outcomes",
            "trader_scores",
            "opportunity_candidates",
            "opportunity_outcomes",
        ]
        with self._connection() as connection:
            return {table: int(connection.execute(f"select count(*) as count from {table}").fetchone()["count"]) for table in tables}

    def save_runner_status(self, runner_id: str, status: str, payload: dict[str, Any]) -> None:
        payload = {**payload, "runner_id": runner_id, "status": status, "heartbeat_at": now_iso()}
        with self._connection() as connection:
            connection.execute(
                """
                insert or replace into runner_status (runner_id, status, heartbeat_at, payload_json)
                values (?, ?, ?, ?)
                """,
                (runner_id, status, payload["heartbeat_at"], json.dumps(payload, ensure_ascii=False)),
            )

    def load_runner_status(self, runner_id: str = "default") -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute("select payload_json from runner_status where runner_id = ?", (runner_id,)).fetchone()
        if not row:
            return None
        return json.loads(row["payload_json"])

    def load_latest_runner_status(self) -> dict[str, Any] | None:
        with self._connection() as connection:
            row = connection.execute("select payload_json from runner_status order by heartbeat_at desc limit 1").fetchone()
        if not row:
            return None
        return json.loads(row["payload_json"])

    def save_learning_note(self, note: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                "insert into learning_notes (cycle_id, created_at, payload_json) values (?, ?, ?)",
                (note.get("cycle_id"), now_iso(), json.dumps(note, ensure_ascii=False)),
            )

    def load_recent_learning_notes(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from learning_notes order by id desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def save_alert(self, alert: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                "insert into alerts (cycle_id, severity, code, created_at, payload_json) values (?, ?, ?, ?, ?)",
                (
                    alert.get("cycle_id"),
                    alert.get("severity", "info"),
                    alert.get("code", "alert"),
                    alert.get("created_at", now_iso()),
                    json.dumps(alert, ensure_ascii=False),
                ),
            )

    def load_recent_alerts(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from alerts order by id desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def save_trader_signal(self, signal: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                insert or ignore into trader_signals
                (signal_id, trader_id, asset, direction, detected_at, actionable, payload_json)
                values (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    signal["signal_id"],
                    signal["trader_id"],
                    signal.get("asset"),
                    signal.get("direction"),
                    signal.get("detected_at", now_iso()),
                    1 if signal.get("actionable") else 0,
                    json.dumps(signal, ensure_ascii=False),
                ),
            )

    def load_trader_signals(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from trader_signals order by detected_at desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def load_pending_trader_signals(self, limit: int = 500) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                select s.payload_json
                from trader_signals s
                left join trader_signal_outcomes o on o.signal_id = s.signal_id
                where o.signal_id is null
                order by s.detected_at asc
                limit ?
                """,
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def save_trader_signal_outcome(self, outcome: dict[str, Any]) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                insert or replace into trader_signal_outcomes
                (signal_id, trader_id, asset, evaluated_at, correct, payload_json)
                values (?, ?, ?, ?, ?, ?)
                """,
                (
                    outcome["signal_id"],
                    outcome["trader_id"],
                    outcome.get("asset"),
                    outcome.get("evaluated_at", now_iso()),
                    1 if outcome.get("correct") else 0,
                    json.dumps(outcome, ensure_ascii=False),
                ),
            )

    def load_trader_signal_outcomes(self, limit: int = 500) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from trader_signal_outcomes order by evaluated_at desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def save_trader_scores(self, scores: list[dict[str, Any]]) -> None:
        with self._connection() as connection:
            for score in scores:
                connection.execute(
                    """
                    insert or replace into trader_scores (trader_id, updated_at, payload_json)
                    values (?, ?, ?)
                    """,
                    (score["trader_id"], now_iso(), json.dumps(score, ensure_ascii=False)),
                )

    def load_trader_scores(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from trader_scores order by json_extract(payload_json, '$.final_score') desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def trader_intel_summary(self) -> dict[str, Any]:
        signals = self.load_trader_signals(limit=50)
        outcomes = self.load_trader_signal_outcomes(limit=50)
        scores = self.load_trader_scores(limit=20)
        return {
            "signals": signals,
            "outcomes": outcomes,
            "scores": scores,
            "counts": {
                "signals": self.counts().get("trader_signals", 0),
                "outcomes": self.counts().get("trader_signal_outcomes", 0),
                "scores": self.counts().get("trader_scores", 0),
            },
            "paper_only": True,
            "decision_influence": "disabled",
        }

    def save_opportunity_candidates(self, candidates: list[dict[str, Any]]) -> None:
        with self._connection() as connection:
            for candidate in candidates:
                connection.execute(
                    """
                    insert into opportunity_candidates
                    (cycle_id, asset, created_cycle_index, selected, would_trade, payload_json)
                    values (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate["cycle_id"],
                        candidate["asset"],
                        int(candidate.get("created_cycle_index") or 0),
                        1 if candidate.get("selected") else 0,
                        1 if candidate.get("would_trade") else 0,
                        json.dumps(candidate, ensure_ascii=False),
                    ),
                )

    def load_recent_opportunity_candidates(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from opportunity_candidates order by id desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def load_pending_opportunity_candidates(self, limit: int = 500) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                select c.payload_json
                from opportunity_candidates c
                left join opportunity_outcomes o on o.cycle_id = c.cycle_id and o.asset = c.asset
                where o.id is null
                order by c.created_cycle_index asc, c.id asc
                limit ?
                """,
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def save_opportunity_outcomes(self, outcomes: list[dict[str, Any]]) -> None:
        with self._connection() as connection:
            for outcome in outcomes:
                connection.execute(
                    """
                    insert or ignore into opportunity_outcomes
                    (cycle_id, asset, evaluated_cycle_index, missed_opportunity, payload_json)
                    values (?, ?, ?, ?, ?)
                    """,
                    (
                        outcome["cycle_id"],
                        outcome["asset"],
                        int(outcome.get("evaluated_cycle_index") or 0),
                        1 if outcome.get("missed_opportunity") else 0,
                        json.dumps(outcome, ensure_ascii=False),
                    ),
                )

    def load_recent_opportunity_outcomes(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connection() as connection:
            rows = connection.execute(
                "select payload_json from opportunity_outcomes order by id desc limit ?",
                (limit,),
            ).fetchall()
        return [json.loads(row["payload_json"]) for row in rows]

    def opportunity_summary(self) -> dict[str, Any]:
        candidates = self.load_recent_opportunity_candidates(limit=100)
        outcomes = self.load_recent_opportunity_outcomes(limit=100)
        missed = [item for item in outcomes if item.get("missed_opportunity")]
        blockers: dict[str, int] = {}
        for candidate in candidates:
            for blocker in candidate.get("blockers", []):
                blockers[blocker] = blockers.get(blocker, 0) + 1
        return {
            "candidates": candidates[:20],
            "outcomes": outcomes[:20],
            "counts": {
                "candidates": self.counts().get("opportunity_candidates", 0),
                "outcomes": self.counts().get("opportunity_outcomes", 0),
                "missed_opportunities": len(missed),
            },
            "top_blockers": sorted(blockers.items(), key=lambda row: row[1], reverse=True)[:10],
        }
