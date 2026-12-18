"""CI exercises all three layers without downloading or publishing personal data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import unittest

import openpyxl
import run


def write_source(name, rows):
    book = openpyxl.Workbook(write_only=True)
    sheet = book.create_sheet("Details")
    sheet.append(run.TABLES[name].split(","))
    for row in rows:
        sheet.append(row)
    book.save(run.DATA / f"{name}.xlsx")


def synthetic_snapshot():
    # Match the fixed source contracts with invented identifiers.
    for name, size in (("Athletes", 11084), ("Coaches", 393), ("Teams", 743)):
        rows = []
        for i in range(size):
            row = [f"Record {i}", f"N{i % 206}", f"D{i % 46}"]
            if name == "Coaches":
                row.append(None if i < 145 else "Open")
            if name == "Teams":
                row = [row[0], row[2], row[1], "Open"]
            rows.append(row)
        if name != "Teams":
            rows.append(rows[-1])
        write_source(name, rows)
    entries = []
    for i in range(46):
        female, male = 118 + (i < 4), 127 + (i < 42)
        entries.append([f"D{i}", female, male, female+male])
    write_source("EntriesGender", entries)
    write_source("Medals", [[i+1, f"N{i}", 4, 4, 3+(i<57), 11+(i<57), i+1]
                            for i in range(93)])


class PipelineTests(unittest.TestCase):
    def test_full_run_and_rejected_refresh(self):
        with TemporaryDirectory() as tmp, patch.object(run, "DATA", Path(tmp)/"data"), \
                patch.object(run, "OUT", Path(tmp)/"output"):
            run.DATA.mkdir()
            synthetic_snapshot()
            run.main()
            gold = run.OUT/"gold"
            before = {p.name:p.read_bytes() for p in gold.glob("*.parquet")}
            self.assertEqual(set(before), {"CountrySummary.parquet","DisciplineSummary.parquet"})
            self.assertEqual(len(list((run.OUT/"bronze").glob("*.csv"))), 5)
            self.assertEqual(len(list((run.OUT/"silver").glob("*/*.parquet"))), 5)
            self.assertEqual(json.loads((run.OUT/"checks.json").read_text()),
                             json.loads((run.ROOT/"output/checks.json").read_text()))
            write_source("Athletes", [["Private test value", None, "D0"]])
            with self.assertRaisesRegex(ValueError, "quarantine"):
                run.main()
            self.assertEqual(before, {p.name:p.read_bytes() for p in gold.glob("*.parquet")})
            reject, = (run.OUT/"quarantine").glob("*/Athletes.jsonl")
            self.assertEqual(json.loads(reject.read_text())["reason"], "missing NOC")
            logs = list((run.OUT/"logs").glob("*/events.jsonl"))
            self.assertEqual(len(logs), 2)
            states = set()
            for path in logs:
                self.assertNotIn("Private test value", path.read_text())
                events = [json.loads(line) for line in path.read_text().splitlines()]
                self.assertEqual(events[-1]["stage"], "pipeline")
                self.assertEqual(events[-1]["run_id"], path.parent.name)
                states.add(events[-1]["status"])
                if path.parent.name == reject.parent.name:
                    self.assertEqual(events[-2]["rejected_rows"], 1)
                    self.assertEqual(events[-1]["status"], "FAILED")
            self.assertEqual(states, {"SUCCEEDED", "FAILED"})

    def test_type_limits(self):
        for row in ({"Rank":"0"}, {"Gold":"2147483648"}, {"NOC":"X"*513}):
            with self.assertRaises(ValueError):
                run.normalize("Medals", row)
