"""Batch ingestion: python import_csv.py readings.csv"""
import csv
import sys

from db import make_engine, raw_readings

METRICS = ("temperature", "vibration", "pressure", "humidity", "power", "speed")

with open(sys.argv[1], newline="") as f:
    batch = [{"machine_id": int(r["machine_id"]), "ts": r["ts"],
              **{k: float(r[k]) if r.get(k) else None for k in METRICS}} for r in csv.DictReader(f)]
if batch:
    with make_engine().begin() as c:
        c.execute(raw_readings.insert(), batch)
print("queued", len(batch))
