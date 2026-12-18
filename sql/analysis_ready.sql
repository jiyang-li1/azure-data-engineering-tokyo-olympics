-- Run after the five tables (or five legacy views) are available.
CREATE VIEW dbo.DimCountry AS
SELECT NOC FROM dbo.Athletes
UNION SELECT NOC FROM dbo.Coaches
UNION SELECT NOC FROM dbo.Teams
UNION SELECT NOC FROM dbo.Medals;
GO
CREATE VIEW dbo.CountrySummary AS
WITH a AS (SELECT NOC, COUNT(*) AS AthleteRows FROM dbo.Athletes GROUP BY NOC),
     c AS (SELECT NOC, COUNT(*) AS CoachRows FROM dbo.Coaches GROUP BY NOC),
     t AS (SELECT NOC, COUNT(*) AS TeamRows FROM dbo.Teams GROUP BY NOC)
SELECT n.NOC, COALESCE(a.AthleteRows,0) AS AthleteRows,
       COALESCE(c.CoachRows,0) AS CoachRows, COALESCE(t.TeamRows,0) AS TeamRows,
       m.MedalRank, m.TotalRank, COALESCE(m.Gold,0) AS Gold,
       COALESCE(m.Silver,0) AS Silver, COALESCE(m.Bronze,0) AS Bronze,
       COALESCE(m.Total,0) AS Total
FROM dbo.DimCountry n LEFT JOIN a ON n.NOC=a.NOC
LEFT JOIN c ON n.NOC=c.NOC LEFT JOIN t ON n.NOC=t.NOC
LEFT JOIN dbo.Medals m ON n.NOC=m.NOC;
GO
CREATE VIEW dbo.DisciplineSummary AS
WITH a AS (SELECT Discipline, COUNT(*) AS AthleteRows FROM dbo.Athletes GROUP BY Discipline),
     c AS (SELECT Discipline, COUNT(*) AS CoachRows FROM dbo.Coaches GROUP BY Discipline),
     t AS (SELECT Discipline, COUNT(*) AS TeamRows FROM dbo.Teams GROUP BY Discipline)
SELECT e.Discipline, e.Female, e.Male, e.Total,
       CAST(e.Female AS float)/NULLIF(e.Total,0) AS FemaleShare,
       CAST(e.Male AS float)/NULLIF(e.Total,0) AS MaleShare,
       COALESCE(a.AthleteRows,0) AS AthleteRows, COALESCE(c.CoachRows,0) AS CoachRows,
       COALESCE(t.TeamRows,0) AS TeamRows
FROM dbo.EntriesGender e LEFT JOIN a ON e.Discipline=a.Discipline
LEFT JOIN c ON e.Discipline=c.Discipline LEFT JOIN t ON e.Discipline=t.Discipline;
GO
