"""Measure identical read queries in isolated schemas. No existing table is reused."""

import csv
import json
import os
from pathlib import Path
from statistics import median
from uuid import uuid4

import psycopg
from psycopg import sql

CASES = {
    "history": "ON orders (customer_id, created_at DESC)",
    "queue": "ON orders (created_at) WHERE status = 'pending'",
    "report": "ON orders (customer_id, status) INCLUDE (amount_cents)",
}
OUT = Path("results")


def measure(db, query):
    rows = db.execute(query).fetchall()
    runs = []
    for _ in range(7):
        plan = db.execute(
            "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query
        ).fetchone()[0][0]
        runs.append(plan)
    middle = median(p["Execution Time"] for p in runs)
    sample = next(p for p in runs if p["Execution Time"] == middle)
    root = sample["Plan"]
    return rows, runs, middle, root["Shared Hit Blocks"] + root["Shared Read Blocks"]


def run(db):
    db.execute("SET max_parallel_workers_per_gather = 0")
    db.execute("SET jit = off")
    db.execute(Path("sql/schema.sql").read_text())
    for table in ("customers", "orders"):
        db.execute(f"VACUUM (ANALYZE) {table}")
    assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 1_000_000
    OUT.mkdir(exist_ok=True)
    stats = []
    plans = {"version": db.execute("SHOW server_version").fetchone()[0]}
    for case, ddl in CASES.items():
        query = Path(f"sql/{case}.sql").read_text()
        before, raw, t0, b0 = measure(db, query)
        db.execute("CREATE INDEX candidate " + ddl)
        size = db.execute("SELECT pg_relation_size('candidate')").fetchone()[0]
        after, indexed, t1, b1 = measure(db, query)
        assert (
            before == after
            and len(after) == {"history": 20, "queue": 50, "report": 100}[case]
        )
        plans[case] = {"before": raw, "after": indexed}
        stats.append([case, t0, t1, b0, b1, size, len(after)])
        db.execute("DROP INDEX candidate")
    (OUT / "plans.json").write_text(json.dumps(plans, indent=2) + "\n")
    with (OUT / "summary.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            "case before_ms after_ms before_buffers after_buffers index_bytes rows".split()
        )
        writer.writerows(stats)
    chart = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="340" viewBox="0 0 720 340">',
        '<rect width="720" height="340" fill="#f6f9fc"/>',
        '<g font-family="sans-serif" fill="#173451" font-size="16">',
        '<text x="24" y="32" font-weight="bold">Время выполнения, мс · медиана семи запусков</text>',
    ]
    scale = 418 / max(max(r[1:3]) for r in stats)
    for i, (case, t0, t1, *_) in enumerate(stats):
        print(case, t0, t1)
        for j, (label, ms, color) in enumerate(
            [("до", t0, "#485e86"), ("после", t1, "#00806a")]
        ):
            y = 58 + i * 92 + j * 30
            width = ms * scale
            chart.append(
                f'<text x="24" y="{y + 16}">{case} · {label}</text><rect x="166" y="{y}" width="{width:.2f}" height="20" fill="{color}"/><text x="{178 + width:.2f}" y="{y + 16}">{ms:.3f}</text>'
            )
    (OUT / "times.svg").write_text("\n".join(chart + ["</g></svg>"]))


if __name__ == "__main__":
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        schema = sql.Identifier("bench_" + uuid4().hex)
        db.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            db.execute(sql.SQL("SET search_path TO {}").format(schema))
            run(db)
        finally:
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
