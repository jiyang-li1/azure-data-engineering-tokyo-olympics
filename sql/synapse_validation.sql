-- Snapshot checks. Every row should be PASS. Run in Tokyo, not master.
WITH checks AS (
    SELECT 'Athletes' AS metric, 11084 AS expected, COUNT(*) AS actual FROM dbo.Athletes
    UNION ALL
    SELECT 'Coaches' AS metric, 393 AS expected, COUNT(*) AS actual FROM dbo.Coaches
    UNION ALL
    SELECT 'Teams' AS metric, 743 AS expected, COUNT(*) AS actual FROM dbo.Teams
    UNION ALL
    SELECT 'EntriesGender' AS metric, 46 AS expected, COUNT(*) AS actual FROM dbo.EntriesGender
    UNION ALL
    SELECT 'Medals' AS metric, 93 AS expected, COUNT(*) AS actual FROM dbo.Medals
    UNION ALL
    SELECT 'DimCountry' AS metric, 206 AS expected, COUNT(*) AS actual FROM dbo.DimCountry
    UNION ALL
    SELECT 'Coaches blank Event' AS metric, 145 AS expected, COUNT(*) AS actual FROM dbo.Coaches WHERE [Event] IS NULL
    UNION ALL
    SELECT 'EntriesGender entries' AS metric, 11316 AS expected, SUM(Total) AS actual FROM dbo.EntriesGender
    UNION ALL
    SELECT 'EntriesGender female' AS metric, 5432 AS expected, SUM(Female) AS actual FROM dbo.EntriesGender
    UNION ALL
    SELECT 'EntriesGender invalid totals' AS metric, 0 AS expected, COUNT(*) AS actual FROM dbo.EntriesGender WHERE Female + Male <> Total OR Total IS NULL OR Male IS NULL OR Female IS NULL
    UNION ALL
    SELECT 'Medals invalid totals' AS metric, 0 AS expected, COUNT(*) AS actual FROM dbo.Medals WHERE Gold + Silver + Bronze <> Total OR Gold IS NULL OR Silver IS NULL OR Bronze IS NULL OR Total IS NULL
    UNION ALL
    SELECT 'CountrySummary medals' AS metric, 1080 AS expected, SUM(Total) AS actual FROM dbo.CountrySummary
    UNION ALL
    SELECT 'CountrySummary athlete rows' AS metric, 11084 AS expected, SUM(AthleteRows) AS actual FROM dbo.CountrySummary
    UNION ALL
    SELECT 'CountrySummary coach rows' AS metric, 393 AS expected, SUM(CoachRows) AS actual FROM dbo.CountrySummary
    UNION ALL
    SELECT 'CountrySummary teams' AS metric, 743 AS expected, SUM(TeamRows) AS actual FROM dbo.CountrySummary
    UNION ALL
    SELECT 'DisciplineSummary athlete rows' AS metric, 11084 AS expected, SUM(AthleteRows) AS actual FROM dbo.DisciplineSummary
    UNION ALL
    SELECT 'DisciplineSummary coach rows' AS metric, 393 AS expected, SUM(CoachRows) AS actual FROM dbo.DisciplineSummary
    UNION ALL
    SELECT 'DisciplineSummary teams' AS metric, 743 AS expected, SUM(TeamRows) AS actual FROM dbo.DisciplineSummary
    UNION ALL
    SELECT 'Athletes duplicates' AS metric, 0 AS expected, COUNT(*) AS actual FROM (SELECT 1 AS x FROM dbo.Athletes GROUP BY Name,NOC,Discipline HAVING COUNT(*)>1) d
    UNION ALL
    SELECT 'Coaches duplicates' AS metric, 0 AS expected, COUNT(*) AS actual FROM (SELECT 1 AS x FROM dbo.Coaches GROUP BY Name,NOC,Discipline,[Event] HAVING COUNT(*)>1) d
    UNION ALL
    SELECT 'Teams duplicates' AS metric, 0 AS expected, COUNT(*) AS actual FROM (SELECT 1 AS x FROM dbo.Teams GROUP BY Name,NOC,Discipline,[Event] HAVING COUNT(*)>1) d
    UNION ALL
    SELECT 'Medals duplicates' AS metric, 0 AS expected, COUNT(*) AS actual FROM (SELECT 1 AS x FROM dbo.Medals GROUP BY NOC HAVING COUNT(*)>1) d
    UNION ALL
    SELECT 'EntriesGender duplicates' AS metric, 0 AS expected, COUNT(*) AS actual FROM (SELECT 1 AS x FROM dbo.EntriesGender GROUP BY Discipline HAVING COUNT(*)>1) d
)
SELECT metric, expected, actual,
       CASE WHEN actual=expected THEN 'PASS' ELSE 'FAIL' END AS result
FROM checks ORDER BY metric;
