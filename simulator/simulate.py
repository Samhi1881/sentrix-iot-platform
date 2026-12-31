"""Send fake sensor readings for 10 machines. Standard library only."""
import datetime as dt
import json
import os
import random
import time
import urllib.request

URL = os.environ.get("API_URL", "http://localhost:5000") + "/api/sensors"
KEY = os.environ["INGEST_KEY"]

while True:
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    batch = [{"machine_id": m, "ts": ts,
              "temperature": round(random.gauss(65, 6), 1),
              "vibration": round(random.gauss(4, 1) + (8 if random.random() < 0.03 else 0), 2),
              "pressure": round(random.gauss(5.5, 0.6), 2),
              "humidity": round(random.gauss(45, 5), 1), "power": round(random.gauss(75, 8), 1),
              "speed": round(random.gauss(1450, 40))} for m in range(1, 11) if random.random() > 0.02]  # some go offline
    for reading in batch:
        if random.random() < 0.05:
            reading["speed"] = 0  # idle
    req = urllib.request.Request(URL, json.dumps({"readings": batch}).encode(),
                                 {"Content-Type": "application/json", "X-API-Key": KEY})
    try:
        urllib.request.urlopen(req, timeout=5)
    except OSError as exc:
        print("send failed:", exc, flush=True)
    time.sleep(5)
