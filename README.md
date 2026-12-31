# SENTRIX

Industrial IoT monitoring: simulated sensors → Flask ingestion API → Python ETL → MySQL → React and React Native.

## System Architecture

The diagram below shows the end-to-end SENTRIX architecture, from industrial telemetry and simulation through ingestion, processing, storage, user interfaces, observability, and infrastructure delivery.

```mermaid
flowchart TB
    subgraph EDGE["Edge & Data Sources"]
        SENSORS["Industrial sensors / machine telemetry<br/>Temperature • Vibration • Pressure • Humidity • Power • Speed"]
        SIM["Python 3.12 sensor simulator<br/>simulator/simulate.py • demo_seed.py"]
    end

    subgraph BACKEND["Ingestion & Application Backend"]
        API["Flask 3 REST API<br/>Python 3.12 • Gunicorn • Flask-CORS"]
        AUTH["JWT authentication • Role-based access<br/>Admin / Engineer • PyJWT"]
        ORM["SQLAlchemy ORM • SQL queries"]
        METRICS["Metrics endpoint"]
        API --- AUTH
        API --- ORM
        API --- METRICS
    end

    subgraph PIPELINE["Processing & Data Pipeline"]
        ETL["Python ETL Worker<br/>Validation • Deduplication • Retries<br/>Quality report • ETL run log"]
        SYNC["Warehouse Sync Worker"]
    end

    subgraph STORES["Data Stores"]
        MYSQL[("MySQL 8.4<br/>Machines • Users • Readings • Alerts<br/>Maintenance • ETL runs")]
        SQLITE[("SQLite<br/>Development / Test")]
        MSSQL[("Microsoft SQL Server 2022<br/>Reporting warehouse")]
    end

    subgraph UX["User Experiences"]
        WEB["Web Dashboard<br/>React 18 • TypeScript 5.5 • Vite 6<br/>Port 5173"]
        MOBILE["Mobile App<br/>React Native • Expo SDK 58 • TypeScript"]
        SUPERSET["Analytics & Reporting<br/>Apache Superset 4.1.1<br/>SENTRIX API • Port 8088"]
    end

    subgraph OBS["Observability & Alerting"]
        VM["VictoriaMetrics<br/>Metrics storage • 8428"]
        VMA["vmalert<br/>Rule evaluation"]
        AM["Alertmanager<br/>Notification routing • 9093"]
        GRAF["Grafana<br/>Dashboards • 3000"]
        CAD["cAdvisor<br/>Container metrics"]
        VM --> VMA --> AM
        VM --> GRAF
        CAD --> VM
    end

    subgraph DELIVERY["Infrastructure & Delivery"]
        DOCKER["Docker • Docker Compose"]
        TF["Terraform • Docker provider"]
        GH["GitHub • GitHub Actions<br/>.github/workflows"]
    end

    SENSORS -->|"HTTP JSON telemetry"| API
    SIM -->|"Simulated readings"| API
    API -->|"Raw readings"| ETL
    ETL -->|"Processed data"| MYSQL
    ETL --> SYNC
    SYNC --> MSSQL
    API --> WEB
    API --> MOBILE
    MYSQL --> SUPERSET
    MSSQL --> SUPERSET
    API --> VM
    DOCKER -.-> BACKEND
    TF -.-> DOCKER
    GH -.-> DELIVERY

    classDef component fill:#fff,stroke:#111,color:#111,stroke-width:1.5px;
    class SENSORS,SIM,API,AUTH,ORM,METRICS,ETL,SYNC,MYSQL,SQLITE,MSSQL,WEB,MOBILE,SUPERSET,VM,VMA,AM,GRAF,CAD,DOCKER,TF,GH component;
```

**Risk scoring note:** Failure risk is based on rules / logistic regression trained on synthetic data; it has not been validated on real machines.

## Screenshots
Taken from a local run on SQLite with simulated data.

### Sign in
![Sign in](docs/screenshots/1-login.png)

### Dashboard
![Dashboard](docs/screenshots/2-dashboard.png)

### Analytics
![Analytics](docs/screenshots/3-analytics.png)

### Operations
![Operations](docs/screenshots/4-operations.png)

### Query performance
![Query performance](docs/screenshots/5-database.png)

## Run
1. Install Docker Desktop.
2. Copy `.env.example` to `.env` and fill in every value (JWT_SECRET: 32+ characters).
3. Run `docker compose up --build`.

| Service | Address |
|---|---|
| Web dashboard | http://localhost:5173 (sign in with ADMIN_EMAIL / ADMIN_PASSWORD) |
| API | http://localhost:5000 |
| Grafana | http://localhost:3000 (user `admin`) |
| Alertmanager | http://localhost:9093 |

## Demo data
After the stack is running: `INGEST_KEY=<your key> python3 simulator/demo_seed.py`
For a clean demo, stop the live `simulator` service first: `docker compose stop simulator`.

## Mobile
    cd mobile
    npm install
    EXPO_PUBLIC_API_URL=http://<your-computer-ip>:5000 npx expo start

Open it in Expo Go on a phone on the same network. This is a local development setup over plain HTTP.

## Tests
    pip install -r backend/requirements.txt pytest
    pytest backend/tests

## Also included
- Roles (admin, engineer), maintenance tickets, factory analytics, rule-based failure risk, anomaly alerts
- ETL run log, quality report, retry; batch import: `docker compose exec -T api python import_csv.py file.csv`
- MSSQL reporting copy (`warehouse` service), Superset on http://localhost:8088 (user `admin`)
- Superset custom endpoint: http://localhost:8088/sentrix/machine-report (sign in first)
- SQL demonstrations: `database/mysql/performance.sql`
- Scripts: `infrastructure/scripts/`

Set every value in `.env`, including MSSQL_PASSWORD and SUPERSET_SECRET_KEY.
The MSSQL image needs an x86-64 machine (or emulation). Give Docker at least 8 GB of memory.
New columns are added to older databases automatically (`backend/migrate.py`).

## Push notifications
Remote push does not work in Expo Go on Android. It needs a development build and an EAS project ID in app.json.

## What has been verified
Run without Docker Compose, with simulated data:
- Backend tests (4, SQLite), web build, API + ETL + web on MySQL 8.0
- Superset 4.1.1 with a three-chart dashboard (export in `superset/dashboard_export.zip`) and the custom endpoint
- VictoriaMetrics, vmalert, Alertmanager (BackendDown, DatabaseDown, EtlRejections fired), Grafana dashboard
- Terraform apply and destroy, using local stand-in images built from release binaries
- Mobile type check and Android JavaScript bundle

## Not built or not verified
- `docker compose up` with the published images, and MySQL 8.4
- MSSQL reporting copy
- cAdvisor and the container CPU and memory panels
- Email or Slack alert receivers
- The mobile app on a phone or emulator, and push notifications
- No custom Superset chart plugin
- Failure probability uses logistic regression trained on synthetic data, not validated on real machines
