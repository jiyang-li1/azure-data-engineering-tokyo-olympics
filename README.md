# Tokyo 2020 | Analysis-ready data on Azure

This pipeline converts five Excel workbooks into typed Parquet tables and validated SQL views. It preserves the distinction between roster records, entries and medals so that joining datasets does not multiply counts.

[PySpark notebook](notebooks/olympic_transformation.ipynb) · [SQL views](sql/analysis_ready.sql) · [Validation results](output/checks.json) · [Azure deployment](azure/README.md)

![Medallion architecture from Azure Data Factory to validated Synapse views](docs/architecture.svg)

## Medallion architecture

| Layer | Azure | Local build | Responsibility |
| --- | --- | --- | --- |
| Bronze | ADLS Gen2 `bronze/` | `output/bronze/` | Preserve five source CSVs with the original headers. |
| Silver | Databricks and ADLS Gen2 `silver/` | `output/silver/` | Validate, clean and type five Parquet tables. |
| Gold | Synapse Serverless SQL views | `output/gold/` | Provide delegation and discipline summaries at separate grains. |

[Data dictionary](docs/data_dictionary.md) · [Quality and run history](docs/operations.md) · [GitHub Actions CI](.github/workflows/ci.yml)

## Data products

The repository includes two aggregate Parquet files. Each is a snapshot of the corresponding SQL view and can be read independently of Azure or the source workbooks.

| Dataset | Grain and key | Rows | Measures |
| --- | --- | ---: | --- |
| [CountrySummary](output/gold/CountrySummary.parquet) | One row per delegation, keyed by `NOC` | 206 | Roster counts, gold, silver, bronze, total medals and source rankings |
| [DisciplineSummary](output/gold/DisciplineSummary.parquet) | One row per discipline, keyed by `Discipline` | 46 | Roster counts, female and male entries, total entries and shares |

```python
import pyarrow.parquet as pq

countries = pq.read_table("output/gold/CountrySummary.parquet")
disciplines = pq.read_table("output/gold/DisciplineSummary.parquet")
print(countries.schema)
print(disciplines.schema)
```

### Field conventions

- `NOC` holds the source delegation name. DimCountry takes the union of all delegation keys. Delegations without medals retain zero medal counts and null ranks.
- `AthleteRows`, `CoachRows` and `TeamRows` count cleaned roster records. The source has no unique person ID. Each roster is aggregated before joining.
- `Total` counts medals in CountrySummary and entries in DisciplineSummary. `FemaleShare` and `MaleShare` are fractions from 0 to 1. For combined groups, divide the summed counts by the summed entries.
- The two views have different keys. The sources do not provide medal counts by discipline or entry shares by delegation.

The [ADF pipeline](azure/adf.json) starts the [Databricks transformation](azure/transform.py) after all five copy activities succeed. [Synapse external tables](sql/external_tables.sql) expose the Parquet files. The [local build](run.py) uses SQLite to execute the same view definitions and [23 validation checks](sql/synapse_validation.sql) with minor dialect changes. It writes the aggregate Parquet files only after the checks pass.

## Data quality

| Source | Raw rows | Clean rows | Rule |
| --- | ---: | ---: | --- |
| Athletes | 11,085 | 11,084 | Remove one exact repeat across name, delegation and discipline. |
| Coaches | 394 | 393 | Remove one exact repeat and preserve 145 unspecified events as null. |
| Teams | 743 | 743 | Require all four fields. |
| EntriesGender | 46 | 46 | Require one row per discipline and reconcile female and male entries. |
| Medals | 93 | 93 | Require one row per delegation and reconcile gold, silver and bronze totals. |

Removed rows stay in the private local audit. The source workbooks, raw CSV files, five detail tables and SQLite database are excluded from version control.

Every local run writes structured events under `output/logs/<run_id>/`. Invalid records go to a private quarantine folder. See [recovery steps](docs/operations.md) for handling a failed refresh.

## Reproduce the pipeline

Use Python 3.13. Seven tests run with the checked-in files alone, including a full synthetic build and a failed refresh. Three integration tests also require the local build.

1. Clone or download the repository and open a terminal in its root.
2. Create an environment with `python -m venv .venv`. Activate it with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS or Linux.

```bash
python -m pip install -r requirements.txt
python -m unittest -v
```

3. Follow the [data setup guide](data/README.md) to place the five workbooks in `data/`.
4. Build the local outputs and rerun the tests.

```bash
python run.py
python -m unittest -v
```

Local outputs under `output/` include the raw CSVs, five typed Parquet folders, `tokyo.sqlite`, `quality.json`, both summary datasets and `checks.json`. Only the two summary files and validation results are tracked.

## Continuous integration

On pushes and pull requests, [GitHub Actions](.github/workflows/ci.yml) checks that the notebook and ARM template match their sources and exercises the pipeline with temporary synthetic inputs. Manual workflow runs are also enabled.

## Validation scope

The local snapshot passed 23 SQL checks and ten Python tests across the [data contracts](test_project.py) and [pipeline tests](test_pipeline.py), including a row-for-row comparison between the Parquet exports and SQL views. The [Azure deployment guide](azure/README.md) covers ADF orchestration and manual CSV uploads. Running the cloud pipeline and confirming the Synapse results still require an Azure environment.

## Data and acknowledgments

- [2021 Olympics in Tokyo on Kaggle](https://www.kaggle.com/datasets/arjunprasadsarkhel/2021-olympics-in-tokyo) credits the Tokyo 2020 website. The [data notes](data/README.md) describe the source schema, transformations and [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) attribution for the adapted statistics.
- [Darshil Parmar's Azure project tutorial](https://www.youtube.com/watch?v=IaA9YNlg5hM) inspired the project.
- [Samarth Naik's Azure pipeline](https://github.com/samnaik-ccs/data-engineering-tokyo-olympics-azure) informed the Unity Catalog setup, deduplication policy and data model. This implementation adds ADF orchestration, an offline build, aggregate Parquet exports and automated reconciliation.
