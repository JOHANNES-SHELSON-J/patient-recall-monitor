import requests
import pandas as pd

URL = "https://api.fda.gov/drug/enforcement.json"

# Recalls reported in the last ~12 months (API max limit = 1000 per request)
params = {
    "search": "report_date:[20250714 TO 20260714]",
    "sort": "report_date:desc",
    "limit": 1000,
}

response = requests.get(URL, params=params, timeout=30)
print("Status code:", response.status_code)

results = response.json()["results"]
print("Recalls received:", len(results))

# Flatten JSON -> table with just the columns we need
recalls = pd.DataFrame([{
    "product": r.get("product_description", ""),
    "reason": r.get("reason_for_recall", ""),
    "classification": r.get("classification", ""),
    "status": r.get("status", ""),
    "report_date": r.get("report_date", ""),
} for r in results])

print(recalls["classification"].value_counts())

# --- The moment of truth: do any of OUR drugs appear in recalls? ---
import re

JUNK_WORDS = {"nda", "abuse-deterrent", "hr"}

def extract_drug_names(description):
    description = re.sub(r"^\d+(\.\d+)?\s*(ML|MG)\s+", "", description, flags=re.IGNORECASE)
    description = re.sub(r"\[.*?\]", "", description)
    parts = description.split(" / ")
    names = []
    for part in parts:
        name = re.split(r"\d", part)[0].strip().lower()
        name = re.sub(r"\s+", " ", name)
        for sub in name.split("/"):
            sub = sub.strip()
            if sub and sub not in JUNK_WORDS:
                names.append(sub)
    return names

meds = pd.read_csv("data/raw/csv/medications.csv")
our_drugs = set()
for desc in meds["DESCRIPTION"].unique():
    our_drugs.update(extract_drug_names(desc))

recalls["product_lower"] = recalls["product"].str.lower()

print("\n--- Our drugs found in recent recalls ---")
hits = 0
for drug in sorted(our_drugs):
    matched = recalls[recalls["product_lower"].str.contains(drug, regex=False)]
    if len(matched) > 0:
        hits += 1
        print(f"{drug}: {len(matched)} recall(s), worst class: {matched['classification'].min()}")
print(f"\nTotal: {hits} of our {len(our_drugs)} drugs have recent recalls")