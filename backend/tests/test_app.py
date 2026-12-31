import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.update(JWT_SECRET="test-secret-that-is-at-least-32-bytes", INGEST_KEY="key",
                  ADMIN_EMAIL="a@b.com", ADMIN_PASSWORD="pw")

from app import create_app  # noqa: E402
from db import make_engine  # noqa: E402
from etl import run_once  # noqa: E402


def test_end_to_end(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/t.db")
    client = create_app(engine).test_client()
    assert client.get("/api/machines").status_code == 401
    good = {"machine_id": 1, "ts": "2027-01-01T00:00:00", "temperature": 60, "vibration": 3, "pressure": 5}
    hot = {**good, "ts": "2027-01-01T00:00:05", "vibration": 12}
    bad = {**good, "ts": "2027-01-01T00:00:10", "temperature": None}
    sent = client.post("/api/sensors", json={"readings": [good, good, hot, bad]},
                       headers={"X-API-Key": "key"})
    assert sent.status_code == 202
    assert run_once(engine) == {"processed": 2, "duplicate": 1, "failed": 1}
    token = client.post("/api/auth/login", json={"email": "a@b.com", "password": "pw"}).json["token"]
    auth = {"Authorization": f"Bearer {token}"}
    first = client.get("/api/machines", headers=auth).json[0]
    assert first["vibration"] == 12 and first["health"] < 80
    alert = client.get("/api/alerts", headers=auth).json[0]
    assert client.post(f"/api/alerts/{alert['id']}/ack", json={"note": "checked"}, headers=auth).status_code == 200
    assert len(client.get("/api/machines/1/readings", headers=auth).json) == 2


def test_roles_tickets_and_analytics(tmp_path):
    engine = make_engine(f"sqlite:///{tmp_path}/r.db")
    client = create_app(engine).test_client()

    def login(email, password):
        token = client.post("/api/auth/login", json={"email": email, "password": password}).json["token"]
        return {"Authorization": f"Bearer {token}"}

    admin = login("a@b.com", "pw")
    new = {"email": "e@b.com", "password": "longpassword"}
    assert client.post("/api/users", json=new, headers=admin).status_code == 201
    assert client.post("/api/users", json=new, headers=admin).status_code == 409
    engineer = login("e@b.com", "longpassword")
    assert client.post("/api/machines", json={"name": "X", "factory": "Y"}, headers=engineer).status_code == 403
    ticket = {"machine_id": 1, "description": "Replace bearing"}
    assert client.post("/api/maintenance", json=ticket, headers=engineer).status_code == 201
    base = {"machine_id": 1, "temperature": 60, "vibration": 3, "pressure": 5}
    batch = [{**base, "ts": f"2027-01-01T00:00:{i:02d}"} for i in range(12)]
    batch.append({**base, "ts": "2027-01-01T00:01:00", "vibration": 6})
    client.post("/api/sensors", json={"readings": batch}, headers={"X-API-Key": "key"})
    run_once(engine)
    assert client.get("/api/alerts", headers=admin).json  # sudden jump is an anomaly
    result = client.get("/api/analytics", headers=admin).json
    assert result["risk"][0]["tickets"] == 1
    assert client.get("/api/machines/1/trends", headers=admin).json
    assert client.get("/api/etl/runs", headers=admin).json[0]["processed"] == 13
    assert b"sentrix_database_up 1" in client.get("/metrics").data
    timing = client.get("/api/db/performance", headers=admin).json
    assert [t["label"] for t in timing] == ["Without index", "With index"]


def test_operations_model_and_migration(tmp_path):
    from sqlalchemy import create_engine, text

    import model
    from app import operations
    from migrate import migrate

    result = operations([("2027-01-01T00:00:00", 1400), ("2027-01-01T00:00:05", 0),
                         ("2027-01-01T00:02:05", 1400)])
    assert result == {"downtime_minutes": 2.0, "utilisation": 66.7}
    assert model.probability(92, 10, 7.5) > 0.5 > model.probability(62, 3, 5.3)
    old = create_engine(f"sqlite:///{tmp_path}/old.db")
    with old.begin() as c:
        for table in ("users", "machines", "raw_readings", "readings"):
            c.execute(text(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)"))
    assert "users.role" in migrate(old)
    assert migrate(old) == []
    client = create_app(make_engine(f"sqlite:///{tmp_path}/o.db")).test_client()
    token = client.post("/api/auth/login", json={"email": "a@b.com", "password": "pw"}).json["token"]
    body = client.get("/api/operations", headers={"Authorization": f"Bearer {token}"}).json
    assert len(body["machines"]) == 10


def test_ongoing_downtime_and_repair_note(tmp_path):
    import datetime as dt

    from app import operations

    now = dt.datetime(2027, 1, 1, 0, 10, tzinfo=dt.timezone.utc)
    assert operations([("2027-01-01T00:00:00", 1400)], now=now)["downtime_minutes"] == 10.0
    client = create_app(make_engine(f"sqlite:///{tmp_path}/n.db")).test_client()
    token = client.post("/api/auth/login", json={"email": "a@b.com", "password": "pw"}).json["token"]
    auth = {"Authorization": f"Bearer {token}"}
    client.post("/api/maintenance", json={"machine_id": 1, "description": "Noise"}, headers=auth)
    client.post("/api/maintenance/1/close", json={"note": "Bearing replaced"}, headers=auth)
    assert client.get("/api/maintenance", headers=auth).json[0]["repair_note"] == "Bearing replaced"
