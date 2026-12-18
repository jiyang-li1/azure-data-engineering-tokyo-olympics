import ast
import re
import sqlite3
from contextlib import closing
import json
import unittest
from run import OUT, ROOT, normalize, pq, TABLES, clean, NUMBERS, RENAME


HAS_BUILD = (OUT/"tokyo.sqlite").is_file()
EXPECTED = dict(Athletes=11084, Coaches=393, Teams=743, EntriesGender=46, Medals=93)


class TokyoTests(unittest.TestCase):
    def test_validation(self):
        self.assertIsNone(normalize("Coaches", {"Event":" "})["Event"])
        self.assertEqual(normalize("Medals",{"Rank":" 1 ","Team/NOC":" Japan "}),
                         {"MedalRank":1,"NOC":"Japan"})
        for bad in ("-1", "2.5", "", "7"):
            with self.assertRaises(ValueError):
                normalize("EntriesGender",{"Female":bad,"Male":"2","Total":"3"})

    def test_public_datasets(self):
        common = {"AthleteRows", "CoachRows", "TeamRows", "Total"}
        specs = [
            ("CountrySummary", "NOC", 206, 1080, {"Gold","Silver","Bronze","MedalRank","TotalRank"}),
            ("DisciplineSummary", "Discipline", 46, 11316, {"Female","Male","FemaleShare","MaleShare"}),
        ]
        for name, key, size, total, fields in specs:
            table = pq.read_table(OUT/"gold"/f"{name}.parquet")
            self.assertEqual(set(table.column_names), common | fields | {key})
            rows = table.to_pylist()
            self.assertEqual(len(rows), size)
            self.assertEqual(len({row[key] for row in rows if row[key]}), size)
            self.assertEqual(sum(row["Total"] for row in rows), total)
            for row in rows:
                if key == "NOC":
                    self.assertEqual(row["Total"], row["Gold"] + row["Silver"] + row["Bronze"])
                    self.assertEqual(row["MedalRank"] is None, row["Total"] == 0)
                else:
                    self.assertEqual(row["Total"], row["Female"] + row["Male"])
                    self.assertAlmostEqual(row["FemaleShare"], row["Female"]/row["Total"])
                    self.assertAlmostEqual(row["MaleShare"], row["Male"]/row["Total"])
        checks = json.loads((OUT/"checks.json").read_text())
        self.assertEqual(len(checks),23)
        self.assertTrue(all(r["actual"]==r["expected"] and r["result"]=="PASS" for r in checks))

    @unittest.skipUnless(HAS_BUILD, "Run python run.py with the five workbooks first")
    def test_snapshot(self):
        expected = EXPECTED
        tables = {t:pq.read_table(OUT/"silver"/t) for t in expected}
        self.assertEqual({k:v.num_rows for k,v in tables.items()},expected)
        medals = tables["Medals"].to_pylist()
        self.assertEqual(sum(r["Total"] for r in medals),1080)
        self.assertTrue({r["NOC"] for r in medals} <= set(tables["Athletes"]["NOC"].to_pylist()))
        self.assertEqual(tables["Coaches"]["Event"].null_count,145)

    def test_deduplication(self):
        r = dict(Name="A",NOC="Japan",Discipline="Swimming")
        rows, report = clean("Athletes",[r,r.copy(),dict(r,Discipline="Diving")])
        self.assertEqual(len(rows),2)
        self.assertEqual(report["duplicates"][0]["kept_record"],2)
        with self.assertRaises(ValueError):
            clean("Teams",[r,r.copy()])
        with self.assertRaises(ValueError):
            clean("Medals",[dict(NOC="Japan",Gold=1),dict(NOC="Japan",Gold=2)])

    @unittest.skipUnless(HAS_BUILD, "Run python run.py with the five workbooks first")
    def test_audit(self):
        quality = json.loads((OUT/"quality.json").read_text())
        for name, audit in quality.items():
            self.assertEqual(audit["removed"],int(name in ("Athletes","Coaches")))
            self.assertEqual(audit["raw_rows"],audit["rows"]+audit["removed"])
            self.assertEqual(sum(audit["nulls"].values()),145 if name == "Coaches" else 0)
        checks = json.loads((OUT/"checks.json").read_text())
        self.assertEqual(len(checks),23)
        self.assertTrue(all(r["result"]=="PASS" for r in checks))

    @unittest.skipUnless(HAS_BUILD, "Run python run.py with the five workbooks first")
    def test_exports_match_sql_views(self):
        with closing(sqlite3.connect((OUT/"tokyo.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
            db.row_factory = sqlite3.Row
            for view, key in (("CountrySummary","NOC"),("DisciplineSummary","Discipline")):
                rows = [dict(row) for row in db.execute(f"SELECT * FROM {view} ORDER BY {key}")]
                self.assertEqual(rows, pq.read_table(OUT/"gold"/f"{view}.parquet").to_pylist())

    def test_notebook(self):
        source = (ROOT/"azure/transform.py").read_text(encoding="utf8")
        nb = json.loads((ROOT/"notebooks/olympic_transformation.ipynb").read_text(encoding="utf8"))
        code = [c["source"] for c in nb["cells"] if c["cell_type"]=="code"]
        parts = source.removeprefix("# Databricks notebook source").split("# COMMAND ----------")
        self.assertEqual(code,[part.strip() for part in parts])
        for cell in code:
            ast.parse(cell)
        config = {n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body
                  if isinstance(n,ast.Assign) and isinstance(n.value,ast.Dict)}
        for t, header in TABLES.items():
            self.assertEqual(config["schemas"][t].split(),[RENAME.get(k,k) for k in header.split(",")])
            self.assertEqual(config["expected"][t],EXPECTED[t])

    def test_pipeline(self):
        folder = ROOT/"azure"
        pipeline = json.loads((folder/"adf.json").read_text())["resources"][-1]["properties"]
        *copies, transform = pipeline["activities"]
        self.assertEqual({a["name"] for a in copies},{"Copy"+t for t in TABLES})
        self.assertEqual({a["activity"] for a in transform["dependsOn"]},{a["name"] for a in copies})
        ddl = (ROOT/"sql/external_tables.sql").read_text()
        for t in TABLES:
            self.assertIn(f"/silver/{t}/*.parquet",(folder/"synapse.sql").read_text())
            block = ddl.split(f"CREATE EXTERNAL TABLE dbo.{t} (")[1].split("GO")[0]
            self.assertIn(f"'{t}/*.parquet'",block)
            fields = re.findall(r"\[(\w+)\] (\w+)",block)
            columns = [RENAME.get(k,k) for k in TABLES[t].split(",")]
            self.assertEqual(fields,[(k,"int" if k in NUMBERS else "varchar") for k in columns])
