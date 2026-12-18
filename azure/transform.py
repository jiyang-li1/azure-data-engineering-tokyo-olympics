# Databricks notebook source
from pyspark.sql import functions as F
import re
import json
from uuid import uuid4
from datetime import datetime, timezone
from contextlib import contextmanager
from time import perf_counter

dbutils.widgets.text("storage", "")
dbutils.widgets.text("run_id", "")
# COMMAND ----------
account = dbutils.widgets.get("storage")
if not re.fullmatch("[a-z0-9]{3,24}", account):
    raise ValueError("Set the storage widget to your ADLS account name")
root = f"abfss://olympics@{account}.dfs.core.windows.net"
schemas = {
    "Athletes": "Name NOC Discipline",
    "Coaches": "Name NOC Discipline Event",
    "Teams": "Name Discipline NOC Event",
    "EntriesGender": "Discipline Female Male Total",
    "Medals": "MedalRank NOC Gold Silver Bronze Total TotalRank"
}
numbers = "MedalRank Gold Silver Bronze Total TotalRank Male Female".split()
expected = {"Athletes":11084, "Coaches":393, "EntriesGender":46, "Medals":93, "Teams":743}
frames = {}
run_id = dbutils.widgets.get("run_id") or uuid4().hex
if not re.fullmatch("[A-Za-z0-9_-]{1,100}", run_id):
    raise ValueError("Invalid run ID")


@contextmanager
def stage(name):
    started = perf_counter()
    event = dict(run_id=run_id, stage=name, status="STARTED",
                 timestamp=datetime.now(timezone.utc).isoformat())
    print(json.dumps(event))
    try:
        yield event
    except Exception as error:
        event.update(status="FAILED", error=type(error).__name__)
        raise
    else:
        event.update(status="SUCCEEDED")
    finally:
        event.update(seconds=round(perf_counter()-started, 4),
                     timestamp=datetime.now(timezone.utc).isoformat())
        print(json.dumps(event))

# COMMAND ----------
for table, columns in schemas.items():
    with stage(table) as metrics:
        src = (spark.read.option("header",True).option("mode","FAILFAST")
               .option("escape", '"').option("multiLine",True)
               .csv(f"{root}/bronze/{table}.csv"))
        names = [{"Team/NOC":"NOC","Rank":"MedalRank","Rank by Total":"TotalRank"}.get(c,c)
                 for c in src.columns]
        if names != columns.split():
            raise ValueError(f"{table}: unexpected schema {names}")
        df = src.toDF(*names)
        exprs = []
        for k in names:
            v = F.regexp_replace(F.col(k), r"(?U)^\s+|\s+$", "")
            if k in numbers:
                exprs.append(F.when(v.rlike("^[0-9]{1,10}$") & ((F.length(v) < 10) | (v <= "2147483647")),v.cast("int")).alias(k))
            else:
                exprs.append(F.when(v != "", v).alias(k))
        df = df.select(*exprs)

        bad = F.lit(False)
        for k in names:
            if (table,k) != ("Coaches","Event"):
                bad = bad | F.col(k).isNull()
            if k not in numbers:
                bad = bad | (F.length(F.encode(F.col(k), "UTF-8")) > 512)
        if "Total" in names:
            bad = bad | (df.Total == 0)
        if table == "Medals":
            bad = bad | (df.MedalRank == 0) | (df.TotalRank == 0)
            bad = bad | (df.Total != df.Gold.cast("long") + df.Silver + df.Bronze)
        if table == "EntriesGender":
            bad = bad | (df.Total != df.Female.cast("long") + df.Male)
        count = df.count()
        rejected = df.filter(bad)
        rejected_count = rejected.count()
        metrics.update(source_rows=count, rejected_rows=rejected_count)
        if rejected_count:
            rejected.write.mode("overwrite").parquet(f"{root}/quarantine/{run_id}/{table}")
        if not count or rejected_count:
            raise ValueError(f"{table}: empty or invalid data")
        key = {"Medals":"NOC","EntriesGender":"Discipline"}.get(table)
        if key and count != df.select(key).distinct().count():
            raise ValueError(f"{table}: repeated {key}")
        distinct = df.dropDuplicates()
        final_count = distinct.count()
        if count != final_count:
            metrics["duplicates_removed"] = count - final_count
            if table not in ("Athletes", "Coaches"):
                raise ValueError(f"{table}: unexpected repeated row")
        nulls = distinct.agg(*[F.count(F.when(F.col(k).isNull(), 1)).alias(k)
                               for k in names]).first().asDict()
        metrics.update(target_rows=final_count, duplicates_removed=count-final_count, nulls=nulls)
        if final_count != expected[table] or (table == "Coaches" and nulls["Event"] != 145):
            raise ValueError(f"{table}: unexpected snapshot")
        frames[table] = distinct

# COMMAND ----------
with stage("reconciliation"):
    entries = frames["EntriesGender"]
    for table in ("Athletes", "Coaches", "Teams"):
        if frames[table].join(entries, "Discipline", "left_anti").take(1):
            raise ValueError(f"{table}: unknown discipline")
    if frames["Medals"].agg(F.sum("Total")).first()[0] != 1080:
        raise ValueError("Medal total mismatch")
    if tuple(entries.agg(F.sum("Female"), F.sum("Total")).first()) != (5432, 11316):
        raise ValueError("Entry totals mismatch")
    if frames["Medals"].join(frames["Athletes"], "NOC", "left_anti").take(1):
        raise ValueError("Unknown medal delegation")

# COMMAND ----------
for table, df in frames.items():
    with stage("publish_" + table) as metrics:
        target = f"{root}/silver/{table}"
        df.write.mode("overwrite").parquet(target)
        actual = spark.read.parquet(target).count()
        if actual != expected[table]:
            raise ValueError(f"{table}: Parquet readback returned {actual}")
        metrics["target_rows"] = actual

