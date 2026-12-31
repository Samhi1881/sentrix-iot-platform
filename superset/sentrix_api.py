"""Custom Flask endpoint added inside Apache Superset (backend extension)."""
import os

from flask import Blueprint, jsonify
from flask_login import current_user
from sqlalchemy import create_engine, text

bp = Blueprint("sentrix", __name__, url_prefix="/sentrix")


@bp.get("/machine-report")
def machine_report():
    if not current_user.is_authenticated:
        return jsonify(error="sign in to Superset"), 401
    engine = create_engine(os.environ["SENTRIX_DB_URI"])
    with engine.connect() as c:
        found = c.execute(text(
            "SELECT m.name, m.factory, ROUND(AVG(r.health), 1) AS health, SUM(r.anomaly) AS anomalies "
            "FROM machines m INNER JOIN readings r ON r.machine_id = m.id "
            "GROUP BY m.id, m.name, m.factory ORDER BY health")).mappings().all()
    return jsonify([{**r, "health": float(r["health"]), "anomalies": int(r["anomalies"])} for r in found])
