import datetime as dt
import logging
import os
import time
from collections import Counter
from functools import wraps

import jwt
from flask import Flask, Response, g, jsonify, request
from flask_cors import CORS
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

import model
from db import (alerts, devices, etl_runs, init_db, machines, maintenance, make_engine,
                raw_readings, readings, users)

METRICS = ("temperature", "vibration", "pressure", "humidity", "power", "speed")

# Window function and CTE: latest reading and recent average per machine.
OVERVIEW_SQL = text("""
WITH ranked AS (
  SELECT machine_id, temperature, vibration, pressure, humidity, power, speed, health, ts,
         ROW_NUMBER() OVER (PARTITION BY machine_id ORDER BY ts DESC) AS rn
  FROM readings
), recent AS (
  SELECT machine_id, AVG(health) AS avg_health FROM ranked WHERE rn <= 20 GROUP BY machine_id
)
SELECT m.id, m.name, m.factory, m.department, r.temperature, r.vibration, r.pressure,
       r.humidity, r.power, r.speed, r.health, r.ts,
       recent.avg_health
FROM machines m
LEFT JOIN ranked r ON r.machine_id = m.id AND r.rn = 1
LEFT JOIN recent ON recent.machine_id = m.id
ORDER BY m.id
""")


FACTORY_SQL = text("""
SELECT m.factory, COUNT(DISTINCT m.id) AS machines, AVG(r.health) AS avg_health,
       SUM(r.anomaly) AS anomalies
FROM machines m LEFT JOIN readings r ON r.machine_id = m.id
GROUP BY m.factory ORDER BY m.factory
""")
# Failure risk: a transparent score from recent health and its change, not a trained model.
RISK_SQL = text("""
WITH ranked AS (
  SELECT machine_id, health, ROW_NUMBER() OVER (PARTITION BY machine_id ORDER BY ts DESC) AS rn
  FROM readings
), windows AS (
  SELECT machine_id,
         AVG(CASE WHEN rn <= 20 THEN health END) AS recent,
         AVG(CASE WHEN rn > 20 AND rn <= 100 THEN health END) AS earlier
  FROM ranked GROUP BY machine_id
)
SELECT m.name, m.factory, w.recent, w.earlier,
       (SELECT COUNT(*) FROM maintenance t WHERE t.machine_id = m.id) AS tickets
FROM windows w INNER JOIN machines m ON m.id = w.machine_id
ORDER BY w.recent
""")
TREND_SQL = text("""
SELECT SUBSTR(ts, 1, 13) AS hour, AVG(temperature) AS temperature, AVG(vibration) AS vibration,
       AVG(health) AS health
FROM readings WHERE machine_id = :machine_id
GROUP BY SUBSTR(ts, 1, 13) ORDER BY hour DESC LIMIT 48
""")


DISTRIBUTION_SQL = text("""
SELECT SUM(CASE WHEN temperature > 80 THEN 1 ELSE 0 END) AS temperature,
       SUM(CASE WHEN vibration > 7 THEN 1 ELSE 0 END) AS vibration,
       SUM(CASE WHEN pressure > 8 THEN 1 ELSE 0 END) AS pressure,
       SUM(anomaly) AS sudden_change
FROM readings
""")


def operations(samples, gap=30, now=None):
    """samples: (ts, speed) in time order. A gap over `gap` seconds counts as downtime."""
    times = [dt.datetime.fromisoformat(ts) for ts, _ in samples]
    downtime = sum(d for d in ((b - a).total_seconds() for a, b in zip(times, times[1:])) if d > gap)
    if now and times:  # still offline: count the time since the last reading
        last = times[-1] if times[-1].tzinfo else times[-1].replace(tzinfo=dt.timezone.utc)
        silent = (now - last).total_seconds()
        downtime += silent if silent > gap else 0
    known = [speed for _, speed in samples if speed is not None]
    running = sum(1 for speed in known if speed > 100)
    return {"downtime_minutes": round(downtime / 60, 1),
            "utilisation": round(100 * running / len(known), 1) if known else None}


def risk_score(recent, earlier):
    decline = max(0, (earlier if earlier is not None else recent) - recent)
    return round(min(100, (100 - recent) + 2 * decline), 1)


def create_app(engine=None):
    app = Flask(__name__)
    CORS(app, origins=os.environ.get("CORS_ORIGIN", "http://localhost:5173").split(","))
    secret = os.environ["JWT_SECRET"]
    ingest_key = os.environ["INGEST_KEY"]
    engine = engine or make_engine()
    init_db(engine, os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    traffic, spent, cache = Counter(), Counter(), {}

    @app.before_request
    def start_timer():
        g.started = time.perf_counter()

    @app.after_request
    def record(response):
        code = str(response.status_code)
        traffic[code] += 1
        spent["seconds"] += time.perf_counter() - g.get("started", time.perf_counter())
        if request.path not in ("/metrics", "/health"):
            app.logger.info("%s %s %s", request.method, request.path, code)
        return response

    @app.errorhandler(IntegrityError)
    def conflict(_):
        return jsonify(error="already exists or refers to a missing record"), 409

    def admin_required(view):
        @login_required
        @wraps(view)
        def wrapper(*args, **kwargs):
            if g.role != "admin":
                return jsonify(error="admin only"), 403
            return view(*args, **kwargs)
        return wrapper

    def paging():
        size = max(1, min(request.args.get("size", 50, type=int), 200))
        return size, (max(1, request.args.get("page", 1, type=int)) - 1) * size

    def login_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            token = request.headers.get("Authorization", "").removeprefix("Bearer ")
            try:
                claims = jwt.decode(token, secret, algorithms=["HS256"])
                g.user, g.role = claims["sub"], claims.get("role", "engineer")
            except jwt.PyJWTError:
                return jsonify(error="unauthorised"), 401
            return view(*args, **kwargs)
        return wrapper

    def body():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    def rows(query, params=None):
        with engine.connect() as c:
            return [dict(r) for r in c.execute(query, params or {}).mappings()]

    @app.get("/health")
    def health():
        rows(text("SELECT 1"))
        return jsonify(status="ok")

    @app.post("/api/auth/login")
    def login():
        data = body()
        found = rows(select(users).where(users.c.email == str(data.get("email", ""))))
        if not found or not check_password_hash(found[0]["password_hash"], str(data.get("password", ""))):
            return jsonify(error="invalid credentials"), 401
        expires = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=8)
        claims = {"sub": found[0]["email"], "role": found[0]["role"], "exp": expires}
        return jsonify(token=jwt.encode(claims, secret, "HS256"), role=found[0]["role"])

    @app.post("/api/users")
    @admin_required
    def add_user():
        data = body()
        email, password = str(data.get("email", "")), str(data.get("password", ""))
        role = data.get("role", "engineer")
        if "@" not in email or len(password) < 8 or role not in ("admin", "engineer"):
            return jsonify(error="need an email, 8+ character password and valid role"), 400
        with engine.begin() as c:
            c.execute(users.insert().values(email=email, role=role,
                                            password_hash=generate_password_hash(password)))
        return jsonify(ok=True), 201

    @app.post("/api/machines")
    @admin_required
    def add_machine():
        data = body()
        name, factory = str(data.get("name", "")).strip(), str(data.get("factory", "")).strip()
        if not name or not factory:
            return jsonify(error="name and factory required"), 400
        with engine.begin() as c:
            department = str(data.get("department") or "Production").strip()
            c.execute(machines.insert().values(name=name[:80], factory=factory[:80],
                                               department=department[:80]))
        return jsonify(ok=True), 201

    @app.post("/api/sensors")
    def ingest():
        if request.headers.get("X-API-Key") != ingest_key:
            return jsonify(error="unauthorised"), 401
        items = body().get("readings")
        if not isinstance(items, list) or not 0 < len(items) <= 1000:
            return jsonify(error="send 1-1000 readings"), 400
        try:
            items = [{**i, "temperature": round((float(i["temperature_f"]) - 32) * 5 / 9, 2)}
                     if i.get("temperature_f") is not None else i for i in items]  # to Celsius
            clean = [{"machine_id": int(i["machine_id"]), "ts": str(i["ts"])[:40],
                      **{k: None if i.get(k) is None else float(i[k])
                         for k in METRICS}} for i in items]
        except (KeyError, TypeError, ValueError):
            return jsonify(error="invalid reading"), 400
        with engine.begin() as c:
            c.execute(raw_readings.insert(), clean)
        return jsonify(accepted=len(clean)), 202

    @app.get("/api/machines")
    @login_required
    def overview():
        return jsonify(rows(OVERVIEW_SQL))

    @app.get("/api/machines/<int:machine_id>/readings")
    @login_required
    def history(machine_id):
        limit = max(1, min(request.args.get("limit", 60, type=int), 500))
        found = rows(select(readings).where(readings.c.machine_id == machine_id)
                     .order_by(readings.c.ts.desc()).limit(limit))
        return jsonify(found[::-1])

    @app.get("/api/alerts")
    @login_required
    def list_alerts():
        found = rows(select(alerts, machines.c.name).join(machines)
                     .order_by(alerts.c.acknowledged, alerts.c.id.desc()).limit(50))
        return jsonify([{**a, "created_at": str(a["created_at"])} for a in found])

    @app.post("/api/alerts/<int:alert_id>/ack")
    @login_required
    def acknowledge(alert_id):
        with engine.begin() as c:
            result = c.execute(alerts.update().where(alerts.c.id == alert_id)
                               .values(acknowledged=1, note=str(body().get("note", ""))[:500]))
        return (jsonify(ok=True), 200) if result.rowcount else (jsonify(error="not found"), 404)

    @app.get("/api/etl/status")
    @login_required
    def etl_status():
        found = rows(select(raw_readings.c.status, func.count().label("total"))
                     .group_by(raw_readings.c.status))
        return jsonify({r["status"]: r["total"] for r in found})

    @app.get("/api/machines/<int:machine_id>/trends")
    @login_required
    def trends(machine_id):
        return jsonify(rows(TREND_SQL, {"machine_id": machine_id})[::-1])

    @app.get("/api/analytics")
    @login_required
    def analytics():
        hit = cache.get("analytics")
        if not hit or time.time() - hit[0] > 10:  # 10 second in-memory cache
            risk = [{**r, "risk": risk_score(float(r["recent"]),
                                             None if r["earlier"] is None else float(r["earlier"]))}
                    for r in rows(RISK_SQL)]
            number = lambda v: None if v is None else round(float(v), 1)
            factories = [{**f, "avg_health": number(f["avg_health"]), "anomalies": int(f["anomalies"] or 0)}
                         for f in rows(FACTORY_SQL)]
            hit = cache["analytics"] = (time.time(), {
                "factories": factories,
                "risk": sorted(({"name": r["name"], "factory": r["factory"], "risk": r["risk"],
                                 "tickets": r["tickets"]} for r in risk), key=lambda r: -r["risk"])})
        return jsonify(hit[1])

    @app.get("/api/operations")
    @login_required
    def operations_report():
        report = []
        for machine in rows(select(machines).order_by(machines.c.id)):
            latest = rows(select(readings).where(readings.c.machine_id == machine["id"])
                          .order_by(readings.c.ts.desc()).limit(500))[::-1]
            tickets = rows(select(func.count().label("n")).select_from(maintenance)
                           .where(maintenance.c.machine_id == machine["id"]))[0]["n"]
            chance = None
            if latest:
                last = latest[-10:]
                chance = round(100 * model.probability(*(sum(r[k] for r in last) / len(last)
                               for k in ("temperature", "vibration", "pressure"))), 1)
            report.append({"name": machine["name"], "department": machine["department"],
                           "tickets": tickets, "failure_probability": chance,
                           **operations([(r["ts"], r["speed"]) for r in latest],
                                       now=dt.datetime.now(dt.timezone.utc))})
        spread = {k: int(v or 0) for k, v in rows(DISTRIBUTION_SQL)[0].items()}
        return jsonify(machines=report, abnormalities=spread)

    @app.get("/api/db/performance")
    @admin_required
    def performance():
        """Time the history query with and without its index, and show each plan."""
        sqlite = engine.dialect.name == "sqlite"
        skip = "NOT INDEXED" if sqlite else "IGNORE INDEX (machine_id)"
        explain = "EXPLAIN QUERY PLAN " if sqlite else "EXPLAIN "
        result = []
        for label, hint in (("Without index", skip), ("With index", "")):
            query = f"SELECT * FROM readings {hint} WHERE machine_id = 3 ORDER BY ts DESC LIMIT 60"
            started = time.perf_counter()
            for _ in range(20):
                rows(text(query))
            elapsed = (time.perf_counter() - started) * 1000 / 20
            plan = "; ".join(" | ".join(f"{v}" for v in r.values()) if not sqlite else r["detail"]
                             for r in rows(text(explain + query)))
            result.append({"label": label, "milliseconds": round(elapsed, 2), "plan": plan})
        return jsonify(result)

    @app.get("/api/maintenance")
    @login_required
    def list_maintenance():
        size, offset = paging()
        found = rows(select(maintenance, machines.c.name).join(machines)
                     .order_by(maintenance.c.id.desc()).limit(size).offset(offset))
        return jsonify([{**r, "created_at": str(r["created_at"])} for r in found])

    @app.post("/api/maintenance")
    @login_required
    def add_maintenance():
        data = body()
        description = str(data.get("description", "")).strip()
        machine_id = data.get("machine_id")
        if not description or not isinstance(machine_id, int):
            return jsonify(error="machine_id and description required"), 400
        if not rows(select(machines.c.id).where(machines.c.id == machine_id)):
            return jsonify(error="unknown machine"), 404
        with engine.begin() as c:
            c.execute(maintenance.insert().values(machine_id=machine_id, created_by=g.user,
                                                  description=description[:500]))
        return jsonify(ok=True), 201

    @app.post("/api/maintenance/<int:ticket_id>/close")
    @login_required
    def close_maintenance(ticket_id):
        with engine.begin() as c:
            result = c.execute(maintenance.update().where(maintenance.c.id == ticket_id)
                               .values(status="closed", repair_note=str(body().get("note", "")).strip()[:500]))
        return (jsonify(ok=True), 200) if result.rowcount else (jsonify(error="not found"), 404)

    @app.post("/api/devices")
    @login_required
    def register_device():
        token = str(body().get("token", ""))
        if not token.startswith("ExponentPushToken[") or len(token) > 200:
            return jsonify(error="invalid token"), 400
        with engine.begin() as c:
            c.execute(devices.delete().where(devices.c.token == token))
            c.execute(devices.insert().values(token=token, email=g.user))
        return jsonify(ok=True)

    @app.get("/api/etl/runs")
    @login_required
    def runs():
        size, offset = paging()
        found = rows(select(etl_runs).order_by(etl_runs.c.id.desc()).limit(size).offset(offset))
        return jsonify([{**r, "started_at": str(r["started_at"])} for r in found])

    @app.get("/api/etl/quality")
    @login_required
    def quality():
        return jsonify(rows(select(raw_readings.c.error, func.count().label("total"))
                            .where(raw_readings.c.status == "failed").group_by(raw_readings.c.error)))

    @app.post("/api/etl/retry")
    @admin_required
    def retry():
        with engine.begin() as c:
            result = c.execute(raw_readings.update().where(raw_readings.c.status == "failed")
                               .values(status="pending", error=None))
        return jsonify(requeued=result.rowcount)

    @app.get("/metrics")
    def metrics():
        try:
            counts = dict.fromkeys(("pending", "processed", "failed", "duplicate"), 0)
            counts.update({r["status"]: r["total"] for r in rows(
                select(raw_readings.c.status, func.count().label("total"))
                .group_by(raw_readings.c.status))})
            lines = ["sentrix_database_up 1"]
            lines += [f'sentrix_etl_records{{status="{k}"}} {v}' for k, v in counts.items()]
        except Exception:
            lines = ["sentrix_database_up 0"]
        lines += [f'sentrix_http_requests_total{{code="{k}"}} {v}' for k, v in traffic.items()]
        lines.append(f"sentrix_http_request_seconds_total {spent['seconds']:.4f}")
        return Response("\n".join(lines) + "\n", mimetype="text/plain")

    return app
