"""Copy daily machine summaries from MySQL into the MSSQL reporting database."""
import os
import time

import pymssql
from sqlalchemy import text

from db import make_engine

SUMMARY = text("""
SELECT r.machine_id, m.name, m.factory, SUBSTR(r.ts, 1, 10) AS day, COUNT(*) AS samples,
       AVG(r.temperature) AS temperature, AVG(r.vibration) AS vibration,
       AVG(r.health) AS health, SUM(r.anomaly) AS anomalies
FROM readings r INNER JOIN machines m ON m.id = r.machine_id
GROUP BY r.machine_id, m.name, m.factory, SUBSTR(r.ts, 1, 10)
""")


def connect(database):
    return pymssql.connect(os.environ.get("MSSQL_HOST", "mssql"), "sa",
                           os.environ["MSSQL_PASSWORD"], database, autocommit=True)


def setup():
    with connect("master") as c:
        c.cursor().execute("IF DB_ID('sentrix') IS NULL CREATE DATABASE sentrix")
    with open(os.environ.get("MSSQL_SCHEMA", "/sql/schema.sql")) as f, connect("sentrix") as c:
        for statement in f.read().split("\nGO\n"):
            if statement.strip():
                c.cursor().execute(statement)


def sync(engine):
    with engine.connect() as source:
        found = source.execute(SUMMARY).mappings().all()
    with connect("sentrix") as target:
        cursor = target.cursor()
        for r in found:
            cursor.callproc("upsert_daily_summary", (
                r["machine_id"], r["name"], r["factory"], r["day"], r["samples"],
                float(r["temperature"]), float(r["vibration"]), float(r["health"]), int(r["anomalies"])))
    return len(found)


if __name__ == "__main__":
    engine, ready = make_engine(), False
    while True:
        try:
            if not ready:
                setup()
                ready = True
            print("synced", sync(engine), flush=True)
        except Exception as exc:
            print("warehouse error:", exc, flush=True)
        time.sleep(60 if ready else 10)
