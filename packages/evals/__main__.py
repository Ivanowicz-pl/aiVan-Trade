from __future__ import annotations

import json

from packages.evals.harness import run_all_evals


def main() -> None:
    results = run_all_evals()
    print(json.dumps([result.__dict__ for result in results], ensure_ascii=False, indent=2))
    if not all(result.passed for result in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

