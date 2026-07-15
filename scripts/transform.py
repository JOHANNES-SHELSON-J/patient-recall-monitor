"""Transform: clean drug names and match patient meds against recalls."""
import re
import pandas as pd

JUNK_WORDS = {"nda", "abuse-deterrent", "hr"}


def extract_drug_names(description):
    """'Amoxicillin 250 MG / Clavulanate 125 MG Oral Tablet' -> ['amoxicillin', 'clavulanate']"""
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


def clean_medications(meds):
    """One row per (prescription, drug): explode combo drugs into separate rows."""
    meds = meds.copy()
    meds = meds.dropna(subset=["DESCRIPTION"])              # drop rows with no description
    meds["drug_name"] = meds["DESCRIPTION"].apply(extract_drug_names)
    meds = meds.explode("drug_name")
    meds = meds.dropna(subset=["drug_name"])                # explode of empty list -> NaN
    meds["drug_name"] = meds["drug_name"].astype(str)       # guarantee strings
    return meds[["PATIENT", "DESCRIPTION", "drug_name", "START", "STOP"]]


def match_recalls(meds_clean, recalls):
    """Return one row per (patient drug x matching recall)."""
    recalls = recalls.copy()
    recalls["product_lower"] = recalls["product"].str.lower()
    matches = []
    for drug in meds_clean["drug_name"].unique():
        hit = recalls[recalls["product_lower"].str.contains(drug, regex=False)]
        for _, r in hit.iterrows():
            matches.append({
                "drug_name": drug,
                "recall_number": r["recall_number"],
                "classification": r["classification"],
                "reason": r["reason"],
                "report_date": r["report_date"],
                "status": r["status"],
            })
    return pd.DataFrame(matches)