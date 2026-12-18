-- Databricks SQL / Unity Catalog. Inspect existing locations before creating one.
SHOW STORAGE CREDENTIALS;
SHOW EXTERNAL LOCATIONS;

CREATE EXTERNAL LOCATION IF NOT EXISTS tokyo_olympics
URL 'abfss://olympics@YOUR_STORAGE.dfs.core.windows.net/'
WITH (STORAGE CREDENTIAL `YOUR_CREDENTIAL`);

DESCRIBE EXTERNAL LOCATION tokyo_olympics;
-- Grant only to the notebook's run identity on this project container.
GRANT READ FILES, WRITE FILES ON EXTERNAL LOCATION tokyo_olympics TO `YOUR_PRINCIPAL`;

-- Run after ingestion, using the identity that executes the notebook.
LIST 'abfss://olympics@YOUR_STORAGE.dfs.core.windows.net/bronze/';
