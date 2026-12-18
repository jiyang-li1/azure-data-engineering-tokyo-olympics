-- Run once in a new serverless database with a UTF-8 collation.
CREATE VIEW dbo.Athletes AS
SELECT * FROM OPENROWSET(
    BULK 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver/Athletes/*.parquet',
    FORMAT = 'PARQUET'
) AS src;
GO
CREATE VIEW dbo.Coaches AS
SELECT * FROM OPENROWSET(
    BULK 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver/Coaches/*.parquet',
    FORMAT = 'PARQUET'
) AS src;
GO
CREATE VIEW dbo.Teams AS
SELECT * FROM OPENROWSET(
    BULK 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver/Teams/*.parquet',
    FORMAT = 'PARQUET'
) AS src;
GO
CREATE VIEW dbo.Medals AS
SELECT * FROM OPENROWSET(
    BULK 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver/Medals/*.parquet',
    FORMAT = 'PARQUET'
) AS src;
GO
CREATE VIEW dbo.EntriesGender AS
SELECT * FROM OPENROWSET(
    BULK 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver/EntriesGender/*.parquet',
    FORMAT = 'PARQUET'
) AS src;
GO
-- Continue with sql/analysis_ready.sql.
