# Visa Debit Card Reconciliation

## 1. Project Overview

This project implements a backend reconciliation pipeline for Visa debit card transactions.

It processes transaction data from three sources:

- **CBS** – Core Banking System
- **CMS** – Card Management System / Switch
- **VISA** – Visa clearing records

The system validates and normalizes source records, matches original transactions, identifies reversals, tracks unresolved cases across daily runs, calculates Turnaround Time (TAT), and generates eligible TTUM adjustment proposals.

**Important:** TTUM proposals are generated for review only. The system does not post financial adjustments to CBS.

## 2. Technology Stack

- Python 3.11
- Pandas
- SQLite
- Pytest

## 3. Project Structure

```text
visa-reconciliation/
├── app/
│   ├── ingestion/
│   ├── reconciliation/
│   ├── database/
│   ├── reporting/
│   ├── services/
│   └── main.py
├── data/
│   ├── input/
│   │   ├── CBS.csv
│   │   ├── CMS.csv
│   │   ├── VISA.csv
│   │   └── TTUM_CBS.csv
│   └── output/
├── tests/
├── requirements.txt
└── README.md
```

## 4. Architecture and Data Flow

The reconciliation pipeline follows this sequence:

```text
CBS.csv ─────┐
CMS.csv ─────┼──> Ingestion and Validation
VISA.csv ────┘              |
                            v
                    Event Normalization
                            |
                            v
                Original Transaction Matching
                            |
                            v
                     Reversal Matching
                            |
                            v
                  Daily Lifecycle Tracking
                            |
                            v
                   Case Consolidation
                            |
                            v
                     TAT Calculation
                            |
                 ┌──────────┴──────────┐
                 v                     v
          SQLite Persistence     TTUM Proposal Engine
                 |                     |
                 └──────────┬──────────┘
                            v
                     Report Generation
                            |
                            v
                       CSV Outputs
```

### Processing stages

1. **Ingestion and validation:** Reads source CSV files and validates required fields, identifiers, dates, amounts, and allowed values.
2. **Normalization:** Converts source records into a common event structure.
3. **Original transaction matching:** Compares CBS, CMS, and Visa transaction records.
4. **Reversal matching:** Identifies full reversals, partial reversals, and inconsistent reversal evidence.
5. **Lifecycle tracking:** Maintains daily case snapshots as transactions and source events become available.
6. **Case consolidation:** Combines matching and reversal results into consolidated reconciliation cases.
7. **TAT calculation:** Calculates case age and determines whether financial action is within TAT, due today, or overdue.
8. **Database persistence:** Stores normalized source events, reconciliation cases, and execution history in SQLite.
9. **TTUM proposal generation:** Generates eligible adjustment proposals and prevents duplicate case/action proposals.
10. **Report generation:** Produces reconciliation, exception, and daily summary reports.

## 5. Setup

### Prerequisites

- Python 3.11 or later
- pip

### Create and activate virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### Install dependencies

```powershell
pip install -r requirements.txt
```

## 6. Input Data

Place the following CSV files inside `data/input/`:

| File | Description |
|---|---|
| CBS.csv | Core Banking System transaction records |
| CMS.csv | Card Management System / Switch events |
| VISA.csv | Visa clearing records |
| TTUM_CBS.csv | Existing CBS adjustment records |

The application validates required columns, identifiers, dates, amounts, and allowed values before processing.

Valid and rejected input records are handled by the ingestion and validation pipeline. Validation errors are written to the output directory.

## 7. Execution

Run the reconciliation pipeline from the project root.

### Run reconciliation for a specified date

```powershell
python -m app.main --run-date 2026-10-11
```

The `--run-date` argument accepts dates in `YYYY-MM-DD` format.

For example:

```powershell
python -m app.main --run-date 2026-10-09
```

If no run date is provided, the default date is `2026-10-11`.

The unified CLI executes all pipeline stages, from input validation through report generation.

### Run automated tests

```powershell
python -m pytest -v
```

## 8. Reconciliation Logic

### 8.1 Original transaction matching

Original transactions are matched using a business key consisting of:

- PAN token
- Authorization code
- Currency

The system compares CBS, CMS, and Visa amounts.

Possible outcomes include:

| Status | Meaning |
|---|---|
| MATCHED | Source records match successfully |
| UNMATCHED | A corresponding source record is missing |
| AMOUNT_MISMATCH | Source amounts differ |
| NEEDS_REVIEW | Duplicate or ambiguous source records require investigation |

Duplicate or ambiguous source events are flagged for review rather than automatically summed.

### 8.2 Reversal matching

Reversals are linked to original transactions using the original transaction reference along with the business key.

The system identifies:

- Fully reversed transactions
- Partially reversed transactions
- Missing reversal records
- Ambiguous or inconsistent reversal records

For partial reversals, the remaining balance is calculated as:

**Residual amount = Original amount − Reversal amount**

For example:

| Description | Amount |
|---|---:|
| Original transaction | 900 |
| Reversal amount | 300 |
| Residual amount | 600 |

The residual amount represents the portion of the original transaction that has not been reversed.

### 8.3 Daily lifecycle tracking

The lifecycle tracker maintains daily snapshots of cases as source events become available.

This allows unresolved cases to transition to reconciled or remain open for further investigation.

Daily lifecycle history is maintained in `case_lifecycle.csv`.

### 8.4 Case consolidation

The case consolidation stage combines original matching results, reversal results, and related transaction information into a consolidated reconciliation case.

Cases retain their identifiers and business keys across processing runs so that existing records can be updated rather than duplicated.

## 9. Turnaround Time (TAT)

TAT is calculated using calendar days.

**TAT age = Run date − Transaction date**

The configured financial action TAT is four calendar days.

| Condition | TAT Status |
|---|---|
| Age less than 4 days | WITHIN_TAT |
| Age equals 4 days | DUE_TODAY |
| Age greater than 4 days | OVERDUE |
| Resolved case | NOT_APPLICABLE |
| Missing transaction date | NOT_CALCULATED |

A case becomes overdue only when its age is greater than four calendar days.

## 10. TTUM Proposal Rules

The system generates proposals only for eligible overdue exceptions supported by the required transaction and reversal evidence.

Before generating a proposal, it checks:

- Existing TTUM adjustment records
- Previously generated proposals
- Reversal confirmation from CMS and Visa
- CBS reversal amount and debit/credit direction
- Original transaction amount
- Remaining adjustment amount

Duplicate proposals are prevented using the case and adjustment direction.

TTUM proposals are persisted in SQLite and exported to `ttum_proposals.csv`.

**No actual CBS ledger posting is performed.** Generated proposals require review and approval outside this pipeline.

If no cases satisfy the eligibility rules, the system generates zero proposals.

## 11. Database Design

The application uses SQLite to persist reconciliation data and execution history.

Database location:

```text
data/reconciliation.db
```

### 11.1 Database tables

| Table | Purpose |
|---|---|
| `source_events` | Stores normalized source event records |
| `reconciliation_cases` | Stores consolidated reconciliation case details |
| `reconciliation_runs` | Records individual pipeline executions |
| `ttum_proposals` | Stores generated TTUM adjustment proposals |

### 11.2 Primary keys and constraints

**source_events**

- `id` is the primary key.
- A unique constraint on `(source, source_event_id)` prevents duplicate source events.

**reconciliation_cases**

- `case_id` is the primary key.
- `business_key` is unique to prevent duplicate reconciliation cases.

**reconciliation_runs**

- `run_id` is the primary key.
- Each execution is recorded separately with its run date and status.

**ttum_proposals**

- `proposal_id` is the primary key.
- `case_id` references `reconciliation_cases`.
- A unique constraint on `(case_id, debit_credit)` prevents duplicate adjustment proposals for the same case and direction.

### 11.3 Indexes

The following indexes are created for commonly used case lookups:

| Index | Column | Purpose |
|---|---|---|
| `idx_cases_status` | `status` | Speeds up filtering by reconciliation status |
| `idx_cases_business_key` | `business_key` | Speeds up business key lookups |

SQLite also creates automatic indexes for unique constraints.

### 11.4 Example open-case query

The following query retrieves cases requiring investigation:

```sql
SELECT
    case_id,
    business_key,
    status,
    reason
FROM reconciliation_cases
WHERE status IN (
    'OPEN',
    'EXCEPTION',
    'NEEDS_REVIEW'
);
```

The status index helps SQLite locate records matching the requested statuses.

### 11.5 Idempotency

The persistence layer uses SQLite upserts for source events and reconciliation cases.

This means:

- Reprocessing the same source event updates its existing record.
- Reprocessing the same reconciliation case updates its existing record.
- Duplicate source events and cases are not created.
- Each pipeline execution is recorded separately in `reconciliation_runs`.

TTUM proposals use a unique case/action constraint to prevent duplicate proposals.

## 12. Generated Outputs

All generated files are stored in `data/output/`.

| Output | Purpose |
|---|---|
| `reconciliation_cases.csv` | Consolidated reconciliation case results |
| `open_exceptions.csv` | Open, exception, and needs-review cases |
| `ttum_proposals.csv` | Eligible TTUM adjustment proposals |
| `daily_summary.csv` | Daily case status statistics |
| `validation_errors.csv` | Input validation errors |
| `normalized_events.csv` | Normalized source events |
| `source_event_mapping.csv` | Mapping of normalized events to source records |
| `original_match_results.csv` | Original transaction matching results |
| `reversal_match_results.csv` | Reversal matching results |
| `case_lifecycle.csv` | Daily lifecycle snapshots |
| `consolidated_cases.csv` | Consolidated case details |

The SQLite database is stored at `data/reconciliation.db`.

## 13. Assumptions, Trade-offs and Limitations

### Assumptions

- The supplied source files contain the required transaction identifiers and reference information.
- PAN tokens, authorization codes, currencies, and original transaction references are used to identify related transactions.
- The configured financial action TAT is four calendar days.
- The run date is supplied through the CLI or uses the configured default date.
- Ambiguous or duplicate source records require manual investigation rather than automatic aggregation.

### Trade-offs

- **SQLite:** Used as a lightweight relational database suitable for this assignment without requiring a separate database server.
- **Pandas:** Used for CSV ingestion, transformation, reconciliation processing, and report generation.
- **CSV lifecycle snapshots:** Daily lifecycle history is maintained as CSV output, while consolidated cases and execution history are persisted in SQLite.
- **Strict TTUM eligibility:** Proposals are generated only when the required evidence is available. This favors avoiding unsupported financial adjustments over maximizing proposal volume.
- **No automatic ledger posting:** TTUM output is limited to proposals so that financial adjustments remain subject to external review and approval.

### Limitations

- The implementation uses the supplied sample data and file-based ingestion.
- Ambiguous cases may require manual investigation.
- TTUM proposals are not automatically posted to CBS.
- The solution is designed for the scope of this assignment rather than a production-scale banking deployment.

## 14. Running Tests

Run the automated test suite:

```powershell
python -m pytest -v
```

The tests cover:

- Input validation
- Normalization
- Original and reversal matching
- TAT calculation
- TTUM eligibility
- TTUM persistence
- Report generation

The test suite can be run from the project root after installing the dependencies.

---

**Project:** Visa Debit Card Reconciliation  
**Implementation:** Python, Pandas and SQLite  
**Execution:** Command-line interface  
**Financial actions:** TTUM proposals only; no automatic CBS posting
