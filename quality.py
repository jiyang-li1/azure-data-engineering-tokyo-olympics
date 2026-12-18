"""Row rules, snapshot contracts and durable audit events."""
from contextlib import contextmanager
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4
import json

EXPECTED = {"Athletes": 11084, "Coaches": 393, "Teams": 743, "Medals": 93, "EntriesGender": 46}
RENAME = {"Team/NOC":"NOC", "Rank":"MedalRank", "Rank by Total":"TotalRank"}
NUMBERS = set("MedalRank TotalRank Gold Silver Bronze Total Female Male".split())


def normalize(table, record):
    row = {}
    for key, value in record.items():
        key = RENAME.get(key, key)
        v = str(value).strip() if value is not None else ""
        if not v and (table, key) != ("Coaches", "Event"):
            raise ValueError(f"missing {key}")
        if key in NUMBERS:
            if not v.isascii() or not v.isdecimal() or len(v) > 10 or int(v) > 2147483647:
                raise ValueError(f"invalid {key}")
            v = int(v)
            if key in ("MedalRank", "TotalRank") and v == 0:
                raise ValueError(f"invalid {key}")
        elif len(v.encode("utf8")) > 512:
            raise ValueError(f"oversize {key}")
        row[key] = v if v != "" else None
    if "Total" in row:
        parts = ["Gold","Silver","Bronze"] if table == "Medals" else ["Female","Male"]
        if sum(row[k] for k in parts) != row["Total"] or row["Total"] == 0:
            raise ValueError("inconsistent total")
    return row


def check_dimensions(tables):
    disciplines = set(tables["EntriesGender"]["Discipline"].to_pylist())
    for name in ("Athletes", "Coaches", "Teams"):
        if set(tables[name]["Discipline"].to_pylist()) - disciplines:
            raise ValueError(f"{name}: unknown discipline")
    if set(tables["Medals"]["NOC"].to_pylist()) - set(tables["Athletes"]["NOC"].to_pylist()):
        raise ValueError("Medals: unknown delegation")


class Audit:
    def __init__(self, output):
        self.run_id = uuid4().hex
        self.folder = output / "logs" / self.run_id
        self.folder.mkdir(parents=True)
        self.quarantine = output / "quarantine" / self.run_id

    def emit(self, stage, status, **fields):
        event = dict(pipeline="tokyo_olympics", run_id=self.run_id, stage=stage,
                     timestamp=datetime.now(timezone.utc).isoformat(), status=status, **fields)
        with (self.folder/"events.jsonl").open("a", encoding="utf8") as stream:
            print(json.dumps(event), file=stream)

    @contextmanager
    def step(self, stage):
        metrics = {}
        start = perf_counter()
        self.emit(stage, "STARTED")
        try:
            yield metrics
        except Exception as exc:
            metrics["error"] = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
            self.emit(stage, "FAILED", seconds=round(perf_counter()-start, 4), **metrics)
            raise
        else:
            self.emit(stage, "SUCCEEDED", seconds=round(perf_counter()-start, 4), **metrics)

    def reject(self, table, number, row, reason):
        self.quarantine.mkdir(parents=True, exist_ok=True)
        with (self.quarantine/f"{table}.jsonl").open("a", encoding="utf8") as stream:
            print(json.dumps(dict(record=number, reason=reason, values=row)), file=stream)
