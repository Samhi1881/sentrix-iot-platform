"""Load 10 minutes of SIMULATED history with several faults, for demos."""
import datetime as dt
import json
import os
import random
import urllib.request

URL = os.environ.get("API_URL", "http://localhost:5000") + "/api/sensors"
KEY = os.environ["INGEST_KEY"]
WEAR = {3: 1.0, 7: 0.75, 9: 0.6}

random.seed(7)
now = dt.datetime.now(dt.timezone.utc)
for step in range(120, -1, -1):
    ts = (now - dt.timedelta(seconds=5 * step)).isoformat(timespec="seconds")
    batch = []
    for m in range(1, 11):
        if (m == 5 and 40 < step < 76) or (m == 10 and step < 20):
            continue
        wear = WEAR.get(m, 0) * max(0, (90 - step) / 90)
        reading = {"machine_id": m, "ts": ts,
                   "temperature": round(random.gauss(63 + 28 * wear, 1.5), 1),
                   "vibration": round(random.gauss(3.8 + 6.5 * wear, 0.3), 2),
                   "pressure": round(random.gauss(5.5, 0.2), 2),
                   "humidity": round(random.gauss(45, 3), 1), "power": round(random.gauss(75, 4), 1),
                   "speed": round(random.gauss(1450, 30))}
        if m == 2 and 30 < step < 55:
            reading["speed"] = 0
        if m == 8 and step in (25, 8):
            reading["vibration"] = 9.5
        if m == 6 and step < 12:
            reading["pressure"] = round(random.gauss(9.2, 0.2), 2)
        batch.append(reading)
    if step in (50, 33):
        batch.append({**batch[0], "ts": ts + "x", "temperature": None})
    request = urllib.request.Request(URL, json.dumps({"readings": batch}).encode(),
                                     {"Content-Type": "application/json", "X-API-Key": KEY})
    urllib.request.urlopen(request, timeout=10)
print("demo history sent")
