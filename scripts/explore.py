import re

JUNK_WORDS = {"nda", "abuse-deterrent", "hr"}

def extract_drug_names(description):
    # remove leading quantity like "1 ML " or "0.5 ML "
    description = re.sub(r"^\d+(\.\d+)?\s*(ML|MG)\s+", "", description, flags=re.IGNORECASE)
    # remove bracketed brand names like [Tegretol]
    description = re.sub(r"\[.*?\]", "", description)
    parts = description.split(" / ")
    names = []
    for part in parts:
        name = re.split(r"\d", part)[0].strip().lower()
        name = re.sub(r"\s+", " ", name)          # collapse double spaces
        # split combos written without spaces: "acetaminophen/hydrocodone"
        for sub in name.split("/"):
            sub = sub.strip()
            if sub and sub not in JUNK_WORDS:
                names.append(sub)
    return names
# --- tests ---
print(extract_drug_names("Acetaminophen 325 MG Oral Tablet"))
print(extract_drug_names("Amoxicillin 250 MG / Clavulanate 125 MG Oral Tablet"))
print(extract_drug_names("1 ML medroxyPROGESTERone acetate 150 MG/ML Injection"))

# --- validate against the full dataset ---
import pandas as pd

meds = pd.read_csv("data/raw/csv/medications.csv")
unique_descriptions = meds["DESCRIPTION"].unique()

all_names = set()
for desc in unique_descriptions:
    for name in extract_drug_names(desc):
        all_names.add(name)

print(f"\n{len(unique_descriptions)} descriptions -> {len(all_names)} unique clean drug names:\n")
for name in sorted(all_names):
    print(name)