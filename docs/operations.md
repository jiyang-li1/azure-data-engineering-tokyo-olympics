# Quality gates and run history

## Validation order

| Stage | Gate | Failure behavior |
| --- | --- | --- |
| Bronze | Five nonempty inputs, expected headers and column order | Stop the refresh on a missing file or schema change. |
| Row checks | Required strings, maximum 512 UTF-8 bytes, nonnegative integer counts, positive ranks and consistent positive totals | Quarantine invalid records from the failing table and stop. |
| Silver | Drop exact repeats only for athletes and coaches. Enforce table counts, unique medal and discipline keys and distinct team rows. | Fail the batch on unexpected duplicates or count drift. |
| Relationships | Every roster discipline occurs in EntriesGender. Every medal delegation occurs in Athletes. | Block release on an unmatched key. |
| Gold | Run [23 SQL checks](../sql/synapse_validation.sql) for completeness, totals, duplicate keys, nulls and join reconciliation. | Local publication stops on any failure. In Synapse, release the views only after verifying every result is PASS. |

Local row rules live in [quality.py](../quality.py). The [notebook source](../azure/transform.py) implements corresponding Spark checks. Schema, duplicate-key and aggregate errors apply to whole datasets and do not create row-level quarantine records. The expected counts are specific to these five workbooks.

## Local audit

Each invocation of `python run.py` prints its run ID. Open `output/logs/<run_id>/events.jsonl` to follow the pipeline, individual tables and Gold step. Each event has a UTC timestamp, run ID, pipeline, stage and status. Terminal events include elapsed seconds. Table events include the available source, rejected, duplicate and target counts. Target counts describe staged rows until the pipeline succeeds.

- `STARTED` followed by `SUCCEEDED` indicates a completed step. Check the final pipeline event to confirm publication.
- `FAILED` records an error. An incomplete run with no terminal event may indicate process termination.
- `output/quarantine/<run_id>/<table>.jsonl` stores invalid source records with CSV record numbers and reasons. Treat these files as private.
- Failed SQL checks are preserved in the run folder as `failed_checks.json`. The last successful `output/checks.json` remains available.

The build uses temporary files and validates before replacing published files. A validation failure leaves the last successful Gold files untouched. File replacement is sequential, so interrupted writes are not a multi-file transaction. Run one writer at a time. Correct the input and rerun the entire snapshot if a write fails.

## Azure audit

In ADF Monitor, inspect the five copy activities and Transform. The ADF run ID is passed into the notebook. Interactive runs generate a UUID when the run_id widget is empty. Databricks prints JSON stage events to notebook output. Search by run ID for input checks, reconciliation and each Silver write. Spark writes normalized invalid rows under `quarantine/<run_id>/<table>/` in ADLS. Restrict that path and retain Bronze for original values.

ADF ends after Silver publication. Run the Synapse validation script separately. Synapse views read the current Silver folders directly, so isolate consumers during writes and rerun a failed batch before releasing the data.

## Continuous integration

The [workflow](../.github/workflows/ci.yml) uses read-only repository access. It regenerates the ARM template and notebook, checks for drift and runs unittest discovery. The [synthetic test](../test_pipeline.py) generates five fictional workbooks in a temporary directory, processes a complete batch and injects a rejection on a second run. It compares the Gold files before and after failure and verifies that the rejected name stays out of the event log.

Three additional tests run only when a local SQLite build exists. They check the actual snapshot, private audit and SQL-to-Parquet equality. CI requires no Kaggle credentials or Azure subscription.
