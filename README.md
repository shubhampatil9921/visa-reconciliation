# Visa Debit Card Reconciliation

## 1. Project Overview

This project implements a backend reconciliation pipeline for Visa debit card transactions.

It ingests transaction data from three sources:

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

## 4. Setup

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

## 5. Input Data

Place the following CSV files inside `data/input/`:

| File | Description |
|---|---|
| CBS.csv | Core Banking System transaction records |
| CMS.csv | Card Management System / Switch events |
| VISA.csv | Visa clearing records |
| TTUM_CBS.csv | Existing CBS adjustment records |

The application validates required columns, identifiers, dates, amounts, and allowed values before processing.

Valid and rejected input records are written to the output directory.

## 6. Execution

Run the following commands from the project root, in order.

### Step 1: Validate input files

```powershell
python -m app.ingestion.inspect_data
```

### Step 2: Normalize source events

```powershell
python -m app.reconciliation.run_normalization
```

### Step 3: Match original transactions

```powershell
python -m app.reconciliation.run_matching
```

### Step 4: Match reversal transactions

```powershell
python -m app.reconciliation.run_reversal_matching
```

### Step 5: Track daily case lifecycle

```powershell
python -m app.reconciliation.run_lifecycle
```

### Step 6: Build consolidated reconciliation cases

```powershell
python -m app.reconciliation.run_case_builder
```

### Step 7: Calculate TAT

```powershell
python -m app.reconciliation.run_tat
```

### Step 8: Generate TTUM proposals

```powershell
python -m app.reconciliation.run_ttum
```

### Step 9: Generate reports

```powershell
python -m app.reporting.report_generator
```

### Step 10: Persist reconciliation data

```powershell
python -m app.database.persistence
```

**Note:** TTUM proposals are persisted automatically by the TTUM runner. The persistence step stores reconciliation data in SQLite.

## 7. Reconciliation Logic

### Original transaction matching

Original transactions are matched using:

- PAN token
- Authorization code
- Currency

The system compares CBS, CMS, and Visa amounts.

Possible outcomes include:

- MATCHED
- UNMATCHED
- AMOUNT_MISMATCH
- NEEDS_REVIEW

Duplicate or ambiguous source events are flagged for review rather than automatically summed.

### Reversal matching

Reversals are linked to original transactions using the original transaction reference along with the business key.

The system identifies:

- Fully reversed transactions
- Partially reversed transactions
- Missing reversal records
- Ambiguous or inconsistent reversal records

### Daily lifecycle tracking

The lifecycle tracker maintains daily snapshots of cases as source events become available.

This allows unresolved cases to transition to reconciled or remain open for further investigation.

## 8. Turnaround Time (TAT)

TAT is calculated using calendar days:

**TAT age = Run date − Transaction date**

The configured financial action TAT is four calendar days.

| Condition | TAT Status |
|---|---|
| Age less than 4 days | WITHIN_TAT |
| Age equals 4 days | DUE_TODAY |
| Age greater than 4 days | OVERDUE |
| Resolved case | NOT_APPLICABLE |
| Missing transaction date | NOT_CALCULATED |

## 9. TTUM Proposal Rules

The system generates proposals only for eligible overdue exceptions supported by the required transaction and reversal evidence.

Before generating a proposal, it checks:

- Existing TTUM adjustment records
- Previously generated proposals
- Reversal confirmation from CMS and Visa
- CBS reversal amount and debit/credit direction
- Original transaction amount
- Remaining adjustment amount

Duplicate proposals are prevented using the case and adjustment direction.

**No actual CBS ledger posting is performed.** Generated proposals require review and approval outside this pipeline.

## 10. Generated Outputs

All generated files are stored in `data/output/`.

| Output | Purpose |
|---|---|
| reconciliation_cases.csv | Consolidated reconciliation case results |
| open_exceptions.csv | Open, exception, and needs-review cases |
| ttum_proposals.csv | Eligible TTUM adjustment proposals |
| daily_summary.csv | Daily case status statistics |
| validation_errors.csv | Input validation errors |
| normalized_events.csv | Normalized source events |
| source_event_mapping.csv | Mapping of normalized events to source records |
| original_match_results.csv | Original transaction matching results |
| reversal_match_results.csv | Reversal matching results |
| case_lifecycle.csv | Daily lifecycle snapshots |
| consolidated_cases.csv | Consolidated case details |

The SQLite database is stored at `data/reconciliation.db`.

## 11. Running Tests

Run the automated test suite:

```powershell
python -m pytest -v
```

The tests cover input validation, normalization, original and reversal matching, TAT calculation, TTUM eligibility, and database persistence.
