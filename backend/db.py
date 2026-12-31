import os
from sqlalchemy import (Column, DateTime, Float, ForeignKey, Integer, MetaData,
                        String, Table, UniqueConstraint, create_engine, func, select)
from werkzeug.security import generate_password_hash

from migrate import migrate

metadata = MetaData()
users = Table("users", metadata,
    Column("id", Integer, primary_key=True),
    Column("email", String(120), unique=True, nullable=False),
    Column("password_hash", String(255), nullable=False),
    Column("role", String(10), nullable=False, server_default="engineer"))
machines = Table("machines", metadata,
    Column("id", Integer, primary_key=True),
    Column("name", String(80), unique=True, nullable=False),
    Column("factory", String(80), nullable=False),
    Column("department", String(80), nullable=False, server_default="Production"))
raw_readings = Table("raw_readings", metadata,
    Column("id", Integer, primary_key=True),
    Column("machine_id", Integer, nullable=False),
    Column("ts", String(40), nullable=False),
    Column("temperature", Float), Column("vibration", Float), Column("pressure", Float),
    Column("humidity", Float), Column("power", Float), Column("speed", Float),
    Column("status", String(10), nullable=False, server_default="pending", index=True),
    Column("error", String(200)))
readings = Table("readings", metadata,
    Column("id", Integer, primary_key=True),
    Column("machine_id", ForeignKey("machines.id"), nullable=False),
    Column("ts", String(40), nullable=False),
    Column("temperature", Float, nullable=False),
    Column("vibration", Float, nullable=False),
    Column("pressure", Float, nullable=False),
    Column("humidity", Float), Column("power", Float), Column("speed", Float),
    Column("health", Float, nullable=False),
    Column("vibration_avg", Float, nullable=False),
    Column("anomaly", Integer, nullable=False, server_default="0"),
    UniqueConstraint("machine_id", "ts"))
alerts = Table("alerts", metadata,
    Column("id", Integer, primary_key=True),
    Column("machine_id", ForeignKey("machines.id"), nullable=False),
    Column("message", String(200), nullable=False),
    Column("created_at", DateTime, server_default=func.now()),
    Column("acknowledged", Integer, nullable=False, server_default="0"),
    Column("note", String(500)))

maintenance = Table("maintenance", metadata,
    Column("id", Integer, primary_key=True),
    Column("machine_id", ForeignKey("machines.id"), nullable=False),
    Column("description", String(500), nullable=False),
    Column("status", String(10), nullable=False, server_default="open"),
    Column("repair_note", String(500)),
    Column("created_by", String(120), nullable=False),
    Column("created_at", DateTime, server_default=func.now()))
etl_runs = Table("etl_runs", metadata,
    Column("id", Integer, primary_key=True),
    Column("started_at", DateTime, server_default=func.now()),
    Column("processed", Integer, nullable=False), Column("duplicate", Integer, nullable=False),
    Column("failed", Integer, nullable=False), Column("seconds", Float, nullable=False))
devices = Table("devices", metadata,
    Column("token", String(200), primary_key=True),
    Column("email", String(120), nullable=False))


def make_engine(url=None):
    return create_engine(url or os.environ.get("DATABASE_URL", "sqlite:///sentrix.db"),
                         pool_pre_ping=True)


def init_db(engine, email, password):
    metadata.create_all(engine)
    migrate(engine)
    with engine.begin() as c:
        if not c.execute(select(users.c.id)).first():
            c.execute(users.insert().values(email=email, password_hash=generate_password_hash(password),
                                            role="admin"))
        if not c.execute(select(machines.c.id)).first():
            c.execute(machines.insert(), [
                {"name": f"Machine-{i:02d}", "factory": "Plant A" if i <= 5 else "Plant B"}
                for i in range(1, 11)])
