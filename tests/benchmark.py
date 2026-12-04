"""Воспроизводимый микрозамер чтения без сети. Не является нагрузочным тестом."""

import csv
import importlib.metadata
import json
import platform
import sqlite3
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app


def main():
    root = Path(__file__).resolve().parents[1]
    client = create_app({"TESTING": True}).test_client()
    rows = []
    for path in ["/api/performances", "/api/performances/1/seats"]:
        for _ in range(5):
            assert client.get(path).status_code == 200
        for n in range(100):
            start = time.perf_counter_ns()
            response = client.get(path)
            elapsed = (time.perf_counter_ns() - start) / 1e6
            assert response.status_code == 200
            rows.append({"path": path, "sample": n + 1, "ms": round(elapsed, 6), "status": 200})
    with (root / "evidence/benchmark.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    results = {}
    for path in sorted(set(r["path"] for r in rows)):
        a = sorted(r["ms"] for r in rows if r["path"] == path)
        results[path] = {
            "n": len(a),
            "median_ms": round(statistics.median(a), 3),
            "p95_ms": round(a[94], 3),
            "max_ms": round(max(a), 3),
        }
    now = datetime.now(timezone.utc)
    data = {
        "run_utc": now.isoformat(),
        "command": "python tests/benchmark.py",
        "user_local_date": now.astimezone(ZoneInfo("Europe/Moscow")).date().isoformat(),
        "python": sys.version,
        "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version,
        "packages": {
            x: importlib.metadata.version(x)
            for x in ["Flask", "Werkzeug", "tzdata", "pytest", "playwright"]
        },
        "method": "Flask test_client, sequential, 5 warmup + 100 measured GET per endpoint; no real network or production load",
        "results": results,
    }
    (root / "evidence/environment.json").write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
