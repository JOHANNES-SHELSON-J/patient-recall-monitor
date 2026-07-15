"""Extract: read patient medications CSV and fetch FDA recalls."""
import requests
import pandas as pd
from datetime import date, timedelta
from pathlib import Path

FDA_URL = "https://api.fda.gov/drug/enforcement.json"

# Project root = one level up from this file (scripts/ -> healthcare_pipeline/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = PROJECT_ROOT / "data" / "raw"


def extract_medications(csv_path=DATA_RAW / "csv" / "medications.csv"):
    """Read patient medication records from CSV."""
    return pd.read_csv(csv_path)


def extract_recalls(days_back=365, limit=1000):
    """Fetch drug recalls reported in the last `days_back` days."""
    end = date.today().strftime("%Y%m%d")
    start = (date.today() - timedelta(days=days_back)).strftime("%Y%m%d")
    params = {
        "search": f"report_date:[{start} TO {end}]",
        "sort": "report_date:desc",
        "limit": limit,
    }
    response = requests.get(FDA_URL, params=params, timeout=30)
    response.raise_for_status()          # crash loudly on API errors
    results = response.json()["results"]
    return pd.DataFrame([{
        "product": r.get("product_description", ""),
        "reason": r.get("reason_for_recall", ""),
        "classification": r.get("classification", ""),
        "status": r.get("status", ""),
        "report_date": r.get("report_date", ""),
        "recall_number": r.get("recall_number", ""),
    } for r in results])