"""Run the full pipeline end-to-end (without Airflow, for testing)."""
from extract import extract_medications, extract_recalls
from transform import clean_medications, match_recalls

meds = extract_medications()
recalls = extract_recalls()
print(f"Extracted: {len(meds)} medication rows, {len(recalls)} recalls")

meds_clean = clean_medications(meds)
print(f"After cleaning/exploding: {len(meds_clean)} rows")

drug_recall_matches = match_recalls(meds_clean, recalls)
print(f"Drug-recall matches: {len(drug_recall_matches)}")

# Affected PATIENTS (the correct grain!)
# Only currently-active prescriptions (no STOP date = still taking it)
active = meds_clean[meds_clean["STOP"].isna()]
print(f"Currently active prescriptions: {len(active)}")

affected = active.merge(drug_recall_matches, on="drug_name")
print(f"Distinct affected patients (active meds only): {affected['PATIENT'].nunique()}")

from datetime import date
from load import load_results

n_affected, n_matches = load_results(affected, drug_recall_matches, run_date=str(date.today()))
print(f"Loaded to database: {n_affected} affected rows, {n_matches} match rows")