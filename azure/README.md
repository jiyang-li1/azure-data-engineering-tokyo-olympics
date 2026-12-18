# Deploy the Azure pipeline

This guide targets an existing Azure subscription and resources. Running cloud services can incur charges. Use a dedicated project container because the notebook overwrites its five output folders. Keep any edits containing environment-specific values outside version control.

This version uses `bronze/` for CSV and `silver/` for Parquet. Gold consists of the Synapse views. For an earlier deployment, redeploy the ADF template and notebook, reload the new folders and point the external data source or views to Silver before validation. See the [operations guide](../docs/operations.md) for logging and recovery.

## 1. Configure storage and identity

1. Create a private `olympics` container in an ADLS Gen2 account with hierarchical namespace enabled. Give the uploader and the Azure Databricks Access Connector managed identity **Storage Blob Data Contributor** on the container. Confirm the network rules permit access.
2. Create a Unity Catalog storage credential for the connector. Open [databricks_setup.sql](../sql/databricks_setup.sql) and substitute the storage account, credential name and notebook principal. Inspect existing locations before creating one. Reuse a covering location if present and adapt the grant accordingly.
3. Run the grant as an administrator. Run the final LIST as the notebook identity after the CSVs arrive. The notebook uses direct ABFSS paths and requires READ FILES and WRITE FILES on the external location.

## 2. Choose one ingestion path

Use PowerShell in the repository root with the Azure CLI authenticated to the target subscription. Check `az account show` before uploading.

### A. Automate Excel ingestion with Azure Data Factory

Enable the factory's system-assigned identity and grant it **Storage Blob Data Contributor** on the same container. Import [transform.py](transform.py) as a Databricks source notebook at `/Shared/TokyoTransform`. Publish a Databricks linked service named `TokyoDBX` in the existing factory. Test the connection and confirm that the run identity can execute the notebook on Unity Catalog compatible compute.

```powershell
$storage = 'YOUR_STORAGE'
$rg = 'YOUR_RESOURCE_GROUP'
$factory = 'YOUR_FACTORY'
foreach ($name in 'Athletes','Coaches','EntriesGender','Medals','Teams') {
    az storage blob upload --account-name $storage --auth-mode login --container-name olympics --name "landing/$name.xlsx" --file "data/$name.xlsx" --overwrite true
    if ($LASTEXITCODE -ne 0) { throw "Upload failed for $name" }
}
az deployment group create --resource-group $rg --template-file azure/adf.json --parameters factory=$factory storage=$storage databricksLink=TokyoDBX notebookPath=/Shared/TokyoTransform
if ($LASTEXITCODE -ne 0) { throw 'ADF deployment failed' }
az datafactory pipeline create-run --resource-group $rg --factory-name $factory --name TokyoOlympics
```

The [ARM template](adf.json) creates or updates TokyoLake, TokyoExcel, TokyoCsv and TokyoOlympics. In ADF Monitor, confirm all five copy activities succeed before Transform starts. They read the Details worksheets from landing/ and write UTF-8 CSV to bronze/.

### B. Upload CSVs and run the notebook manually

Run the [local build](../README.md#reproduce-the-pipeline) first. This route also works for an interactive workspace without an ADF-linked cluster.

```powershell
$storage = 'YOUR_STORAGE'
az storage blob upload-batch --account-name $storage --auth-mode login --destination olympics --destination-path bronze --source output/bronze --pattern '*.csv' --overwrite true
```

Import the [notebook](../notebooks/olympic_transformation.ipynb), select Unity Catalog compatible compute and run the first cell. Set the storage widget to the account name, then run the remaining cells.

Both paths read the same five CSV files and write Parquet under `silver/<TableName>/`. Run only one path at a time. A failed write can leave a partially refreshed set of tables. Rerun the entire batch and validate before releasing the data.

## 3. Serve data through Synapse

Use the Built-in serverless SQL pool with Microsoft Entra passthrough. The deployer needs SQL object creation privileges. Readers need SQL access and storage read access, such as **Storage Blob Data Reader** on the container.

1. In master, run `CREATE DATABASE Tokyo COLLATE Latin1_General_100_BIN2_UTF8;` once. Switch the query window to Tokyo.
2. Replace YOUR_STORAGE in [external_tables.sql](../sql/external_tables.sql) and run it once. Alternatively, use [synapse.sql](synapse.sql) for OPENROWSET views with bulk read permissions. These two scripts use the same five object names, so choose one.
3. Run [analysis_ready.sql](../sql/analysis_ready.sql) once to create the dimensions and summaries. Reuse these objects on future refreshes.
4. Run [synapse_validation.sql](../sql/synapse_validation.sql) and compare all 23 results with the [local baseline](../output/checks.json). Once all checks pass, the CountrySummary and DisciplineSummary views are ready to query.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Storage returns 403 | Check the actual execution principal, connector role, path coverage, network policy and Unity Catalog grants. |
| Invalid object name | Check the selected database and the Parquet folder capitalization. |
| A count differs | Compare source versions and check all five writes completed in the same run. |

Edit [transform.py](transform.py) for Spark changes. Run `python azure/build.py` from the repository root to regenerate the ADF template and interactive notebook together.

Further reading covers [Unity Catalog permissions](https://learn.microsoft.com/azure/databricks/connect/unity-catalog/cloud-storage/manage-external-locations) and [Synapse external tables](https://learn.microsoft.com/en-us/azure/synapse-analytics/sql/develop-tables-external-tables).
