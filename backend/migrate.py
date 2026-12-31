"""Small forward-only migrations for databases created by an earlier version."""
from sqlalchemy import inspect, text

# (table, column, definition). Append only.
COLUMNS = [
    ("users", "role", "VARCHAR(10) NOT NULL DEFAULT 'engineer'"),
    ("machines", "department", "VARCHAR(80) NOT NULL DEFAULT 'Production'"),
    *[(t, c, "FLOAT") for t in ("raw_readings", "readings") for c in ("humidity", "power", "speed")],
    ("readings", "vibration_avg", "FLOAT NOT NULL DEFAULT 0"),
    ("readings", "anomaly", "INTEGER NOT NULL DEFAULT 0"),
    ("maintenance", "repair_note", "VARCHAR(500)"),
]


def migrate(engine):
    applied = []
    with engine.begin() as c:
        for table, column, definition in COLUMNS:
            if not inspect(c).has_table(table):
                continue
            if column not in {x["name"] for x in inspect(c).get_columns(table)}:
                c.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
                applied.append(f"{table}.{column}")
    return applied
