from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
import sqlite3
import re
import csv
import json
from quality import Audit, EXPECTED, normalize, check_dimensions, RENAME, NUMBERS
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
DATA = ROOT / "data"
TABLES = {
    "Athletes": "Name,NOC,Discipline",
    "Coaches": "Name,NOC,Discipline,Event",
    "Teams": "Name,Discipline,NOC,Event",
    "EntriesGender": "Discipline,Female,Male,Total",
    "Medals": "Rank,Team/NOC,Gold,Silver,Bronze,Total,Rank by Total"
}
def extract(table, out, log, metrics):
    book = openpyxl.load_workbook(DATA / (table+".xlsx"), read_only=True, data_only=True)
    try:
        values = book["Details"].values
        header = next(values)
        if list(header) != TABLES[table].split(","):
            raise ValueError(f"{table}: unexpected columns {header}")
        records = [r for r in values if any(x not in ("", None) for x in r)]
    finally:
        book.close()
    if not records:
        raise ValueError(f"{table} empty")
    raw = out / "bronze" / (table+".csv")
    raw.parent.mkdir(parents=True, exist_ok=True)
    with raw.open("w",encoding="utf8",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(records)
    metrics.update(source_rows=len(records), rejected_rows=0)
    rows = []
    with raw.open(encoding="utf8",newline="") as f:
        for i, record in enumerate(csv.DictReader(f),2):
            try:
                rows.append(normalize(table,record))
            except ValueError as e:
                log.reject(table, i, record, str(e))
                metrics["rejected_rows"] += 1
    if metrics["rejected_rows"]:
        raise ValueError(f"{table}: rejected rows in quarantine")
    return rows


def clean(table, rows):
    unique = {}
    removed = []
    for line, row in enumerate(rows, 2):
        key = tuple(sorted(row.items()))
        if key in unique:
            if table not in ("Athletes", "Coaches"):
                raise ValueError(f"{table}: unexpected repeated row")
            removed.append(dict(csv_record=line, kept_record=unique[key][0], values=row))
        else:
            unique[key] = (line, row)
    result = [r for _, r in unique.values()]
    key = {"Medals":"NOC", "EntriesGender":"Discipline"}.get(table)
    if key and len({r[key] for r in result}) != len(result):
        raise ValueError(f"{table}: duplicate {key}")
    audit = dict(raw_rows=len(rows), rows=len(result), removed=len(removed),
                 nulls={k:sum(r[k] is None for r in result) for k in result[0]},
                 duplicates=removed)
    return result, audit


def build_database(out, tables, log, metrics):
    # Use the same SELECT expressions as Synapse. Only the DDL dialect changes.
    with closing(sqlite3.connect(out/"tokyo.sqlite")) as db:
        db.row_factory = sqlite3.Row
        for name, table in tables.items():
            fields = ", ".join(f'[{k}] {"INTEGER" if k in NUMBERS else "TEXT"}'
                               for k in table.column_names)
            db.execute(f'CREATE TABLE {name} ({fields})')
            params = ",".join("?" for _ in table.column_names)
            db.executemany(f"INSERT INTO {name} VALUES ({params})",
                           (tuple(r.values()) for r in table.to_pylist()))
        sql = (ROOT/"sql/analysis_ready.sql").read_text(encoding="utf8")
        sql = re.sub(r"(?m)^GO\s*$", "", sql.replace("dbo.", ""))
        db.executescript(sql)
        checks = (ROOT/"sql/synapse_validation.sql").read_text(encoding="utf8")
        results = [dict(row) for row in db.execute(checks.replace("dbo.", ""))]
        (out/"checks.json").write_text(json.dumps(results, indent=2))
        metrics["checks"] = len(results)
        failed = [row for row in results if row["result"] != "PASS"]
        if failed:
            (log.folder/"failed_checks.json").write_text(json.dumps(failed, indent=2))
            raise ValueError(f"Tokyo snapshot mismatch: {failed}")
        print(f"{len(results)} SQL checks passed")
        (out/"gold").mkdir()
        for view, key in (("CountrySummary", "NOC"), ("DisciplineSummary", "Discipline")):
            records = [dict(row) for row in db.execute(f"SELECT * FROM {view} ORDER BY {key}")]
            if len({row[key] for row in records}) != len(records) or any(not row[key] for row in records):
                raise ValueError(f"{view}: invalid key {key}")
            pq.write_table(pa.Table.from_pylist(records), out/"gold"/f"{view}.parquet")


            metrics[view] = len(records)


def build(out, log):
    audit, tables = {}, {}
    for name in TABLES:
        with log.step(name) as metrics:
            rows, audit[name] = clean(name, extract(name, out, log, metrics))
            metrics.update(target_rows=len(rows), duplicates_removed=audit[name]["removed"])
            if len(rows) != EXPECTED[name]:
                raise ValueError(f"{name}: unexpected clean count")
            path = out/"silver"/name/"part-00000.parquet"
            path.parent.mkdir(parents=True, exist_ok=True)
            schema = pa.schema([(k, pa.int32() if k in NUMBERS else pa.string()) for k in rows[0]])
            pq.write_table(pa.Table.from_pylist(rows, schema=schema), path)
            tables[name] = pq.read_table(path)
            if tables[name].num_rows != len(rows):
                raise ValueError(f"{name}: Parquet readback mismatch")
    (out/"quality.json").write_text(json.dumps(audit, indent=2))
    with log.step("gold") as metrics:
        check_dimensions(tables)
        build_database(out, tables, log, metrics)


def main():
    log = Audit(OUT)
    print("Run ID:", log.run_id)
    with log.step("pipeline"):
        missing = [f"{t}.xlsx" for t in TABLES if not (DATA/f"{t}.xlsx").is_file()]
        if missing:
            raise ValueError("See data/README.md. Missing inputs in data/: " + ", ".join(missing))
        with TemporaryDirectory(dir=OUT) as staging:
            tmp = Path(staging)
            build(tmp, log)
            for file in tmp.rglob("*"):
                if file.is_file():
                    dest = OUT/file.relative_to(tmp)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    file.replace(dest)


if __name__ == "__main__":
    main()
