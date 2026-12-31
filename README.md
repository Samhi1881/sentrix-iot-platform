# SENTRIX — Industrial IoT Monitoring & Predictive Analytics

SENTRIX is an industrial IoT monitoring platform that simulates machine telemetry, ingests readings through a Flask API, processes data with Python ETL, and presents operational insights through a React dashboard and a React Native mobile app.

## Stack

- **Frontend:** React, TypeScript, Vite
- **Mobile:** React Native, Expo
- **Backend:** Python, Flask
- **Data:** MySQL, MSSQL, Python ETL
- **BI:** Apache Superset with a custom Flask endpoint
- **DevOps:** Docker, Docker Compose, Bash, Terraform (local Docker provider), GitHub Actions
- **Observability:** VictoriaMetrics, Grafana, Alertmanager

## Features in the supplied project

- Simulated industrial sensor readings and ingestion API
- Machine, factory, user, alert and maintenance workflows
- Python ETL, CSV import, quality reporting and retry handling
- React dashboard and Expo mobile client
- MySQL operational storage and MSSQL reporting-copy service
- Superset dashboard export and custom machine-report endpoint
- VictoriaMetrics scrape configuration, alert rules and Grafana dashboard provisioning
- Docker Compose stack, automation scripts and CI workflow

## Run locally

1. Copy `.env.example` to `.env` and set the required values. Never commit the real `.env` file.
2. Start the stack:

   ```bash
   docker compose up --build
   ```

3. Open the web dashboard at `http://localhost:5173`, the API at `http://localhost:5000`, Grafana at `http://localhost:3000`, Superset at `http://localhost:8088`, and Alertmanager at `http://localhost:9093`.

See the project README and infrastructure scripts for demo-data, testing, mobile, and troubleshooting instructions.

## Verification notes

The supplied project documentation records successful checks for the backend tests, web build, API/ETL/web against MySQL, Superset dashboard/custom endpoint, VictoriaMetrics/vmalert/Alertmanager, Terraform workflow, and mobile type-check/bundle.

It also explicitly lists items not yet verified, including the complete Docker Compose stack with published images, MSSQL reporting copy, some container metrics, real-device mobile/push behaviour, and a custom Superset chart plugin. Treat these as pending until independently tested.

## Security

Use local-only development credentials in `.env`. Do not commit secrets, API keys, passwords, private datasets, or production credentials.
