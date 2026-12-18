-- Run once in a NEW serverless SQL database (Tokyo), using Entra passthrough.
-- Replace YOUR_STORAGE. This is the alternative to the five OPENROWSET views.
CREATE EXTERNAL DATA SOURCE TokyoLake WITH (
    LOCATION = 'https://YOUR_STORAGE.dfs.core.windows.net/olympics/silver'
);
GO
CREATE EXTERNAL FILE FORMAT TokyoParquet WITH (FORMAT_TYPE = PARQUET);
GO
CREATE EXTERNAL TABLE dbo.Athletes (
    [Name] varchar(512),
    [NOC] varchar(512),
    [Discipline] varchar(512)
) WITH (
    LOCATION = 'Athletes/*.parquet',
    DATA_SOURCE = TokyoLake, FILE_FORMAT = TokyoParquet
);
GO
CREATE EXTERNAL TABLE dbo.Coaches (
    [Name] varchar(512),
    [NOC] varchar(512),
    [Discipline] varchar(512),
    [Event] varchar(512)
) WITH (
    LOCATION = 'Coaches/*.parquet',
    DATA_SOURCE = TokyoLake, FILE_FORMAT = TokyoParquet
);
GO
CREATE EXTERNAL TABLE dbo.Teams (
    [Name] varchar(512),
    [Discipline] varchar(512),
    [NOC] varchar(512),
    [Event] varchar(512)
) WITH (
    LOCATION = 'Teams/*.parquet',
    DATA_SOURCE = TokyoLake, FILE_FORMAT = TokyoParquet
);
GO
CREATE EXTERNAL TABLE dbo.Medals (
    [MedalRank] int,
    [NOC] varchar(512),
    [Gold] int,
    [Silver] int,
    [Bronze] int,
    [Total] int,
    [TotalRank] int
) WITH (
    LOCATION = 'Medals/*.parquet',
    DATA_SOURCE = TokyoLake, FILE_FORMAT = TokyoParquet
);
GO
CREATE EXTERNAL TABLE dbo.EntriesGender (
    [Discipline] varchar(512),
    [Female] int,
    [Male] int,
    [Total] int
) WITH (
    LOCATION = 'EntriesGender/*.parquet',
    DATA_SOURCE = TokyoLake, FILE_FORMAT = TokyoParquet
);
GO
