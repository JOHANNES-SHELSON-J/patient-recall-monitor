# Patient Medication Recall Monitor

An automated daily ETL pipeline that answers a real patient-safety question: **"Are any of our patients currently taking a drug the FDA just recalled — who are they, and how severe is the recall?"**

Built with **Apache Airflow 3**, **Python/Pandas**, **SQLite**, and the live **openFDA API**.

```
        EXTRACT                     TRANSFORM                      LOAD & REPORT
┌──────────────────────┐   ┌──────────────────────────┐   ┌─────────────────────────┐
│ Patient medications  │   │ Regex drug-name cleaning │   │ Idempotent load to      │
│ (Synthea CSV,        │──►│ Combo-drug explosion     │──►│ SQLite                  │
│  42,989 records)     │   │ Substring matching       │   │ Data-quality gate       │
│                      │   │ against recalls          │   │ Daily severity report   │
│ FDA drug recalls     │──►│ Grain correction:        │   │ (by recall class +      │
│ (openFDA API, live,  │   │ prescriptions →          │   │  top drugs by exposure) │
│  rolling 12 months)  │   │ distinct patients        │   │                         │
└──────────────────────┘   └──────────────────────────┘   └─────────────────────────┘
```

## Results (July 2026 run)

- **824** FDA recall records ingested from the last 12 months (29 Class I, 725 Class II, 69 Class III)
- **23 of 113** unique drugs in the patient population had active recalls
- **439 distinct patients** flagged on *currently active* prescriptions of recalled drugs
- Top exposure: hydrochlorothiazide (219 patients), amlodipine (112), chlorthalidone (83) — blood-pressure medications dominate recall exposure

## Why synthetic patient data?

Patient-level medication records are Protected Health Information under HIPAA and are never publicly available. This project uses [Synthea](https://synthetichealth.github.io/synthea/) — the industry-standard synthetic patient generator — for the patient side, while the recall side is **real, live FDA data**.

## Architecture

### Airflow DAG (`dags/recall_monitor_dag.py`)

```
extract_meds_task ──────┐
                        ├──► match_and_load_task ──► quality_check_task ──► report_task
extract_recalls_task ───┘
```

- **Parallel extracts** — CSV and API tasks have no dependency on each other, so they run simultaneously
- **Differentiated retries** — the external API task gets 3 retries with 2-minute delays (external services fail more than local files); other tasks get 2
- **Data passed via Parquet files, not XCom** — XCom is for small metadata; 49k-row DataFrames go through storage
- **Quality gate** — the pipeline fails loudly if zero rows load, blocking a garbage report downstream
- **Daily schedule** — cron `0 6 * * *` (6:00 AM), `catchup=False`
- **Idempotent loads** — delete-then-insert keyed on `run_date`, so crash-and-retry never duplicates data (verified: running the pipeline twice yields identical row counts)

### Pipeline modules (`scripts/`)

| File | Responsibility |
|---|---|
| `extract.py` | Read Synthea medications CSV; fetch openFDA enforcement reports with a rolling date window and `raise_for_status()` for loud failures |
| `transform.py` | Regex-based drug-name extraction; combo-drug explosion; recall matching |
| `load.py` | Idempotent SQLite writes (`affected_patients`, `recall_matches`) |
| `report.py` | SQL summary: distinct patients by recall classification + top drugs by exposure |
| `run_pipeline.py` | Standalone end-to-end runner for local testing without Airflow |

## Data-engineering lessons this project surfaced

These were real bugs hit and fixed during development — kept here because they are the point:

1. **The fan-out join.** Merging prescriptions with recalls on `drug_name` multiplied rows (one drug had 12 recalls → every prescription ×12), producing more "affected rows" than rows existed. Counting `DISTINCT` patients — the correct grain — fixed the report.
2. **Silently wrong ≠ erroring.** The first end-to-end run completed without a single error and reported 90% of patients affected — a number that failed the smell test. Root causes: counting prescriptions from any year (a 2011 prescription poses no risk from a 2026 recall) and substring over-matching. Filtering to currently active prescriptions dropped the figure to a defensible 439.
3. **Never trust data to be complete.** `NaN` descriptions crashed string operations mid-pipeline (`TypeError: requires string, not float`). Defensive `dropna` + type enforcement fixed it.
4. **Real text is messier than your first regex.** Drug descriptions contained leading quantities ("1 ML medroxyPROGESTERone..."), units with slashes ("MG/ML") that faked combo-drug separators, bracketed brand names, and junk tokens. The extraction function was validated against all 134 unique descriptions.
5. **Retries earn their keep.** On the first scheduled run, `report_task` failed transiently (two near-simultaneous runs contending over SQLite) and self-healed on retry #2 — also a live demonstration of why production deployments use Postgres over SQLite for concurrent writes.

## Known limitations

- **Substring matching over-flags** — short/generic names (e.g. "vitamin b") match loosely inside long FDA product descriptions. A production version would match on NDC codes or RxNorm identifiers instead of free text.
- **2 of 134 descriptions lose their drug name** — patterns like "NDA020800 0.3 ML Epinephrine..." put the name after the digits, which the before-first-digit rule can't reach. Documented rather than over-engineered.
- **SQLite** is fine for a single-machine daily batch; concurrent writers need Postgres.
- Recall matching is at the drug level, not batch/lot level — a real system would join on lot numbers where available.

## Running it yourself

```bash
# 1. Environment
python3 -m venv venv && source venv/bin/activate
pip install apache-airflow pandas requests pyarrow  # use Airflow constraint files in practice

# 2. Data
cd data/raw
wget https://synthetichealth.github.io/synthea-sample-data/downloads/synthea_sample_data_csv_apr2020.zip
unzip synthea_sample_data_csv_apr2020.zip

# 3. Test the pipeline standalone
cd ../../scripts && python run_pipeline.py

# 4. Orchestrate
cp dags/recall_monitor_dag.py $AIRFLOW_HOME/dags/   # update sys.path inside to your clone location
airflow standalone                                   # then trigger `recall_monitor` at localhost:8080
```

## Stack

Python · Pandas · Apache Airflow 3 (TaskFlow API) · SQLite · openFDA REST API · Regex · Parquet · WSL2

---

*Built by [Johannes Johnson](https://www.linkedin.com/in/johannes-johnson-882636257/) · [Portfolio](https://johannes-johnson-portfolio.vercel.app) · [GitHub](https://github.com/JOHANNES-SHELSON-J)*
