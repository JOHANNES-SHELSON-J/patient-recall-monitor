"""Load: write pipeline results into SQLite."""
import sqlite3
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "recall_monitor.db"


def load_results(affected, drug_recall_matches, run_date):
    """Write affected patients + matches to SQLite, replacing today's data (idempotent)."""
    conn = sqlite3.connect(DB_PATH)

    affected = affected.copy()
    affected["run_date"] = run_date
    matches = drug_recall_matches.copy()
    matches["run_date"] = run_date

    # Idempotency: delete this run_date's rows first, so re-runs don't duplicate
    conn.execute("DELETE FROM affected_patients WHERE run_date = ?", (run_date,)) \
        if table_exists(conn, "affected_patients") else None
    conn.execute("DELETE FROM recall_matches WHERE run_date = ?", (run_date,)) \
        if table_exists(conn, "recall_matches") else None

    affected.to_sql("affected_patients", conn, if_exists="append", index=False)
    matches.to_sql("recall_matches", conn, if_exists="append", index=False)

    conn.commit()
    conn.close()
    return len(affected), len(matches)


def table_exists(conn, name):
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,)
    )
    return cur.fetchone() is not None