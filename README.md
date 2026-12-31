# SENTRIX

Industrial IoT monitoring and predictive maintenance platform: simulated sensors → Flask ingestion API → Python ETL → MySQL → React and React Native.

## Screenshots
The screenshots in `docs/screenshots/` show the sign-in, dashboard, analytics, operations, database, Superset and Grafana views.

## Run locally
1. Install Docker Desktop.
2. Copy `.env.example` to `.env` and fill in every value. Use a JWT secret of at least 32 characters.
3. Run:

   ```bash
   docker compose up --build
   ```

| Service | Address |
|---|---|
| Web dashboard | http://localhost:5173 |
| API | http://localhost:5000 |
| Grafana | http://localhost:3000 |
| Superset | http://localhost:8088 |
| Alertmanager | http://localhost:9093 |

Use the admin email and password configured in your local `.env` file.

## Demo data
After the stack is running, seed demo readings:

```bash
INGEST_KEY=<your-key> python3 simulator/demo_seed.py
```

For a clean demo, stop the live simulator first:

```bash
docker compose stop simulator
```

## Mobile
```bash
cd mobile
npm install
EXPO_PUBLIC_API_URL=http://<your-computer-ip>:5000 npx expo start
```

Open the app in Expo Go on a phone connected to the same network. This local development setup uses HTTP.

## Tests
```bash
pip install -r backend/requirements.txt pytest
pytest backend/tests
```

## Included
- Admin and engineer roles, maintenance tickets and factory analytics
- Rule-based failure risk scoring and anomaly alerts
- ETL run logs, quality reports, retry handling and CSV import
- MSSQL reporting-copy service
- Apache Superset dashboard export and custom machine-report endpoint
- MySQL performance SQL examples
- Docker Compose, Terraform and Bash automation scripts
- VictoriaMetrics, vmalert, Alertmanager and Grafana provisioning
- GitHub Actions CI for backend, web, mobile, Docker and integration checks

## Verification notes
The supplied project notes report successful backend tests, web build, API/ETL/web against MySQL, Superset dashboard and custom endpoint, VictoriaMetrics/vmalert/Alertmanager checks, Terraform apply/destroy, and mobile type-check and Android JavaScript bundle.

The following are explicitly not yet verified: full Docker Compose with published images and MySQL 8.4, MSSQL reporting copy, cAdvisor container metrics, external alert receivers, mobile on a physical device/emulator and push notifications, and a custom Superset chart plugin. The failure probability model is trained on synthetic data and is not validated on real machines.

## Security
Never commit the real `.env` file, passwords, tokens, or production credentials. Configure local values using `.env.example`.
