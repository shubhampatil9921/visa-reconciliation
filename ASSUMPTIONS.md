# Assumptions, Trade-offs and Known Gaps

## 1. Assumptions

- CBS, CMS and Visa records contain sufficient transaction identifiers and reference information for reconciliation.
- Original transactions are identified using PAN token, authorization code and currency.
- Reversals are linked to original transactions using the original transaction reference and business key.
- The financial action TAT is four calendar days.
- A case becomes overdue only when its age exceeds four calendar days.
- Duplicate or ambiguous source records are flagged for investigation instead of being automatically aggregated.
- TTUM adjustments are proposals only and require external review and approval.

## 2. Design Trade-offs

- **SQLite:** Selected as a lightweight relational database without requiring a separate database server.
- **Pandas:** Used for CSV ingestion, transformation, reconciliation processing and report generation.
- **CSV lifecycle history:** Daily lifecycle snapshots are maintained in CSV files, while consolidated cases and execution history are persisted in SQLite.
- **Strict TTUM eligibility:** Proposals are generated only when the required transaction and reversal evidence is available. This prioritizes avoiding incorrect financial adjustments.
- **Idempotent persistence:** Unique constraints and upserts prevent duplicate source events and reconciliation cases when the same data is processed again.

## 3. Known Gaps and Limitations

- The implementation uses file-based ingestion and the supplied sample dataset.
- Ambiguous transactions may require manual investigation.
- Lifecycle snapshots are maintained in CSV rather than a dedicated database history table.
- TTUM proposals are not automatically posted to CBS.
- Production deployment would require additional operational controls, monitoring, access management and integration with actual banking systems.

## 4. Sample Data Observation

The supplied sample produced no eligible TTUM proposals because the proposal engine applies strict evidence and duplicate checks. This does not indicate a pipeline failure; it reflects the eligibility rules applied to the sample transactions.

## 5. Validation

The complete automated test suite contains 38 tests, all of which passed during the final verification run.

The reconciliation pipeline also completed successfully for the run date 2026-10-11, producing the required five report files.
