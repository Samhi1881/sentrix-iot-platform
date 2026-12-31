"""Extract pending raw rows, validate and transform them, load clean rows."""
import json
import os
import time
import urllib.request
from sqlalchemy import select
from db import alerts, devices, etl_runs, machines, make_engine, raw_readings, readings

LIMITS = {"temperature": (-20, 150), "vibration": (0, 50), "pressure": (0, 20)}
OPTIONAL = {"humidity": (0, 100), "power": (0, 500), "speed": (0, 10000)}
WARN = {"temperature": 80, "vibration": 7, "pressure": 8}


def validate(row):
    for key, (low, high) in LIMITS.items():
        value = row[key]
        if value is None:
            return f"missing {key}"
        if not low <= value <= high:
            return f"{key} out of range"
    for key, (low, high) in OPTIONAL.items():
        if row.get(key) is not None and not low <= row[key] <= high:
            return f"{key} out of range"
    return None


def is_anomaly(value, history):
    """Flag a value more than 4 standard deviations from recent readings."""
    if len(history) < 10:
        return 0
    mean = sum(history) / len(history)
    spread = (sum((x - mean) ** 2 for x in history) / len(history)) ** 0.5
    return int(abs(value - mean) > 4 * max(spread, 0.5))


def notify(tokens, message):
    """Send an Expo push notification. A failure never stops the pipeline."""
    payload = json.dumps([{"to": t, "title": "SENTRIX alert", "body": message} for t in tokens]).encode()
    for attempt in range(3):
        try:
            urllib.request.urlopen(urllib.request.Request(
                "https://exp.host/--/api/v2/push/send", payload,
                {"Content-Type": "application/json"}), timeout=5)
            return
        except OSError as exc:
            print("push failed:", exc, flush=True)
            time.sleep(2 ** attempt)


def health_score(row):
    """100 is healthy; lose points for each percent above a warning level."""
    excess = sum(max(0, row[k] - limit) / limit for k, limit in WARN.items())
    return round(max(0, 100 - excess * 100), 1)


def run_once(engine, batch=500):
    counts = {"processed": 0, "duplicate": 0, "failed": 0}
    started, new_alerts = time.time(), []
    with engine.begin() as c:
        rows = c.execute(select(raw_readings).where(raw_readings.c.status == "pending")
                         .order_by(raw_readings.c.id).limit(batch)).mappings().all()
        known = set(c.execute(select(machines.c.id)).scalars())
        for row in rows:
            error = validate(row) or (None if row["machine_id"] in known else "unknown machine")
            if error:
                status = "failed"
            elif c.execute(select(readings.c.id).where(
                    readings.c.machine_id == row["machine_id"], readings.c.ts == row["ts"])).first():
                status = "duplicate"
            else:
                status = "processed"
                health = health_score(row)
                history = list(c.execute(select(readings.c.vibration)
                    .where(readings.c.machine_id == row["machine_id"])
                    .order_by(readings.c.ts.desc()).limit(20)).scalars())
                recent = [row["vibration"], *history[:4]]
                anomaly = is_anomaly(row["vibration"], history)
                c.execute(readings.insert().values(
                    health=health, anomaly=anomaly, vibration_avg=round(sum(recent) / len(recent), 2),
                    **{k: row[k] for k in ("machine_id", "ts", *LIMITS, *OPTIONAL)}))
                if health < 80 or anomaly:
                    open_alert = c.execute(select(alerts.c.id).where(
                        alerts.c.machine_id == row["machine_id"], alerts.c.acknowledged == 0)).first()
                    if not open_alert:
                        reason = f"Health {health}" + (", unusual vibration" if anomaly else "")
                        message = reason
                        c.execute(alerts.insert().values(machine_id=row["machine_id"], message=message))
                        new_alerts.append(message)
            c.execute(raw_readings.update().where(raw_readings.c.id == row["id"])
                      .values(status=status, error=error))
            counts[status] += 1
        if rows:
            c.execute(etl_runs.insert().values(seconds=round(time.time() - started, 3), **counts))
        tokens = list(c.execute(select(devices.c.token)).scalars())
    for message in new_alerts if tokens else []:
        notify(tokens, message)
    return counts


if __name__ == "__main__":
    engine = make_engine()
    delay = int(os.environ.get("ETL_INTERVAL", "5"))
    failures = 0
    while True:
        try:
            print(run_once(engine), flush=True)
            failures = 0
        except Exception as exc:  # keep the worker alive while the database starts
            failures += 1
            print("ETL error:", exc, flush=True)
        time.sleep(min(delay * 2 ** failures, 60))  # back off while retrying
