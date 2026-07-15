"""Daily patient medication recall monitoring pipeline."""
import sys
from datetime import datetime

# Make our project's scripts importable by Airflow
sys.path.insert(0, "/home/johan/healthcare_pipeline/scripts")

from airflow.decorators import dag, task


@dag(
    dag_id="recall_monitor",
    description="Flag patients on recalled drugs (Synthea CSV + openFDA API)",
    start_date=datetime(2026, 7, 1),
    schedule="0 6 * * *",          # every day at 6:00 AM
    catchup=False,
    default_args={"retries": 2, "retry_delay": 60},
    tags=["healthcare", "etl", "portfolio"],
)
def recall_monitor():

    @task
    def extract_meds_task():
        from extract import extract_medications
        from transform import clean_medications
        meds = extract_medications()
        meds_clean = clean_medications(meds)
        path = "/home/johan/healthcare_pipeline/data/processed/meds_clean.parquet"
        meds_clean.to_parquet(path)
        return path

    @task(retries=3, retry_delay=120)     # API is flakier: more retries
    def extract_recalls_task():
        from extract import extract_recalls
        recalls = extract_recalls()
        path = "/home/johan/healthcare_pipeline/data/processed/recalls.parquet"
        recalls.to_parquet(path)
        return path

    @task
    def match_and_load_task(meds_path, recalls_path):
        import pandas as pd
        from datetime import date
        from transform import match_recalls
        from load import load_results

        meds_clean = pd.read_parquet(meds_path)
        recalls = pd.read_parquet(recalls_path)

        matches = match_recalls(meds_clean, recalls)
        active = meds_clean[meds_clean["STOP"].isna()]
        affected = active.merge(matches, on="drug_name")

        run_date = str(date.today())
        n_aff, n_match = load_results(affected, matches, run_date)
        print(f"Loaded {n_aff} affected rows, {n_match} matches")
        return run_date

    @task
    def quality_check_task(run_date):
        import sqlite3
        conn = sqlite3.connect("/home/johan/healthcare_pipeline/data/processed/recall_monitor.db")
        n = conn.execute(
            "SELECT COUNT(*) FROM affected_patients WHERE run_date = ?", (run_date,)
        ).fetchone()[0]
        conn.close()
        if n == 0:
            raise ValueError("Quality check FAILED: zero affected rows loaded")
        print(f"Quality check passed: {n} rows for {run_date}")
        return run_date

    @task
    def report_task(run_date):
        from report import generate_report
        return generate_report(run_date)

    # --- Wiring: the pipeline shape ---
    meds_path = extract_meds_task()
    recalls_path = extract_recalls_task()
    run_date = match_and_load_task(meds_path, recalls_path)
    checked = quality_check_task(run_date)
    report_task(checked)


recall_monitor()