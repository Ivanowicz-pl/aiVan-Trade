from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from apps.worker.engine import ArenaEngine
from packages.analysis.reports import build_run_report


ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "apps" / "dashboard" / "public"
ENGINE = ArenaEngine(
    config_dir=ROOT / "config",
    audit_path=ROOT / "data" / "audit.jsonl",
    state_path=ROOT / os.environ.get("STATE_DB_PATH", "data/state.db"),
    starting_cash_pln=float(os.environ.get("PORTFOLIO_STARTING_CASH_PLN", "10000")),
    risk_profile_name=os.environ.get("RISK_PROFILE_NAME", "paper_safe"),
)


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _admin_authorized(self) -> bool:
        expected = os.environ.get("ADMIN_API_TOKEN", "")
        if not expected:
            return True
        return self.headers.get("X-Admin-Token", "") == expected

    def _handle_run(self, query: dict[str, list[str]]) -> None:
        if not self._admin_authorized():
            self._send_json({"error": "admin token required"}, 401)
            return
        count = min(max(int(query.get("cycles", ["1"])[0]), 1), 100)
        mode = query.get("mode", ["paper"])[0]
        if mode not in {"paper", "shadow", "backtest"}:
            self._send_json({"error": "live modes are disabled in this MVP"}, 400)
            return
        self._send_json({"results": ENGINE.run_many(count, mode=mode), "state": ENGINE.state()})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/state":
            self._send_json(ENGINE.state())
            return
        if parsed.path == "/api/run":
            self._send_json({"error": "use POST /api/run for mutating execution"}, 405)
            return
        if parsed.path == "/api/report":
            self._send_json(
                build_run_report(
                    label=f"{ENGINE.trader_agent_mode}_{ENGINE.market_data_provider_name}",
                    cycles=ENGINE.cycles,
                    starting_cash_pln=ENGINE.portfolio.starting_cash_pln,
                    fees_paid_pln=ENGINE.portfolio.fees_paid_pln,
                    market_data_provider=ENGINE.market_data_provider_name,
                )
            )
            return
        if parsed.path == "/api/autonomy":
            self._send_json(ENGINE.autonomy_policy.summary())
            return
        if parsed.path == "/api/trader-intel":
            self._send_json(ENGINE.trader_intel_state())
            return
        if parsed.path == "/api/opportunities":
            self._send_json(ENGINE.opportunity_state())
            return
        if parsed.path in {"/", "/index.html"}:
            self._send_file(PUBLIC / "index.html", "text/html; charset=utf-8")
            return
        if parsed.path == "/styles.css":
            self._send_file(PUBLIC / "styles.css", "text/css; charset=utf-8")
            return
        if parsed.path == "/app.js":
            self._send_file(PUBLIC / "app.js", "application/javascript; charset=utf-8")
            return
        self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/run":
            self._handle_run(parse_qs(parsed.query))
            return
        self._send_json({"error": "not found"}, 404)

    def log_message(self, format: str, *args: object) -> None:
        return


def main() -> None:
    host = os.environ.get("APP_HOST", "127.0.0.1")
    port = int(os.environ.get("APP_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"AI Capital Arena running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
