"""Report: daily summary of recall exposure."""
import sqlite3
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "processed" / "recall_monitor.db"
REPORT_DIR = PROJECT_ROOT / "data" / "processed"


def generate_report(run_date):
    conn = sqlite3.connect(DB_PATH)

    summary = pd.read_sql("""
        SELECT
            m.classification,
            COUNT(DISTINCT a.PATIENT)   AS affected_patients,
            COUNT(DISTINCT a.drug_name) AS drugs_involved
        FROM affected_patients a
        JOIN recall_matches m
          ON a.drug_name = m.drug_name AND a.run_date = m.run_date
        WHERE a.run_date = ?
        GROUP BY m.classification
        ORDER BY m.classification
    """, conn, params=(run_date,))

    top_drugs = pd.read_sql("""
        SELECT drug_name, COUNT(DISTINCT PATIENT) AS patients
        FROM affected_patients
        WHERE run_date = ?
        GROUP BY drug_name
        ORDER BY patients DESC
        LIMIT 10
    """, conn, params=(run_date,))

    conn.close()

    report_path = REPORT_DIR / f"daily_report_{run_date}.csv"
    summary.to_csv(report_path, index=False)

    print(f"=== Recall Exposure Report — {run_date} ===")
    print(summary.to_string(index=False))
    print("\nTop 10 drugs by affected patients:")
    print(top_drugs.to_string(index=False))
    print(f"\nSaved: {report_path}")
    return str(report_path)


if __name__ == "__main__":
    from datetime import date
    generate_report(str(date.today()))