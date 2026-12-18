# Data dictionary

The snapshot covers Tokyo 2020. All keys are case-sensitive source labels after trimming. Names are not stable person identifiers. The table counts below form the acceptance baseline for this snapshot.

## Bronze · source records

Five UTF-8 CSV files under `bronze/` preserve the original [header order and row counts](../data/README.md). Treat values as strings until validation. The local extractor skips completely blank worksheet rows. The original Excel workbook is the source of record for formatting.

## Silver · typed Parquet

One folder per table under `silver/`. All columns are required except Coaches.Event. Text maps to Spark string and Synapse varchar(512) under the UTF-8 database collation. Integer columns are signed 32-bit values restricted to the nonnegative range. The medal ranks must be positive.

| Table | Rows | Unit of observation | Uniqueness rule |
| --- | ---: | --- | --- |
| Athletes | 11,084 | Athlete roster entry | Name + NOC + Discipline |
| Coaches | 393 | Coach assignment | Name + NOC + Discipline + Event, treating null events as equal |
| Teams | 743 | Team registration | Name + Discipline + NOC + Event |
| Medals | 93 | Awarded delegation | NOC |
| EntriesGender | 46 | Discipline | Discipline |

| Field | Type | Tables | Definition |
| --- | --- | --- | --- |
| Name | string | Athletes, Coaches, Teams | Person or team label. Never join rosters on this field. |
| NOC | string | Athletes, Coaches, Teams, Medals | Delegation name. Medals uses Team/NOC in Bronze. |
| Discipline | string | Athletes, Coaches, Teams, EntriesGender | Sport discipline as classified by the source. |
| Event | string | Coaches, Teams | Event category. Coaches may have no specific event. |
| MedalRank | int32 | Medals | Original Rank, using the source medal ordering. Ties are possible. |
| TotalRank | int32 | Medals | Original Rank by Total, using the source total medal ordering. |
| Gold, Silver, Bronze | int32 | Medals | Medal counts by type for the delegation. |
| Female, Male | int32 | EntriesGender | Entries in each source category for the discipline. |
| Total | int32 | Medals, EntriesGender | Positive sum of the corresponding counts within the row. |

## Gold · analysis-ready views

[SQL definitions](../sql/analysis_ready.sql) are shared by Synapse and the local SQLite build. DimCountry contains a single string column, NOC, from the union of four delegation-bearing tables. It has 206 unique records. Joining each roster after aggregation prevents a many-to-many expansion.

The following types refer to the two published Parquet files. Integer values from SQLite are stored as int64. Synapse returns SQL int for counts in these views. Fields are populated unless explicitly marked nullable.

| Output | Field | Parquet type | Derivation |
| --- | --- | --- | --- |
| CountrySummary | NOC | string | Unique delegation key from DimCountry. |
| DisciplineSummary | Discipline | string | Unique discipline key from EntriesGender. |
| Both | AthleteRows | int64 | Clean athlete rows grouped by the output key. |
| Both | CoachRows | int64 | Clean coach rows grouped by the output key. |
| Both | TeamRows | int64 | Registered teams grouped by the output key. |
| CountrySummary | MedalRank, TotalRank | int64, nullable | Source ranks. Both are null for delegations absent from Medals. |
| CountrySummary | Gold, Silver, Bronze, Total | int64 | Counts from Medals. Missing delegations receive zero counts. |
| DisciplineSummary | Female, Male, Total | int64 | Counts from EntriesGender. Total is the number of entries. |
| DisciplineSummary | FemaleShare, MaleShare | float64 | Category entries divided by Total. Valid shares range from 0 to 1. |

The country file contains 206 rows and the discipline file contains 46. Missing roster groups contribute zero rows. Keep the two grains separate. Aggregating shares across disciplines requires summing the counts first and then dividing.

## Ownership of intermediate data

The public files contain only group-level counts, ranks, shares and keys. Restrict the source files, Silver tables, SQLite database, quality audit and quarantine to authorized operators. Use the [operations guide](operations.md) for validation and recovery.
