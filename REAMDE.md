# Climate Dashboard (Airflow + DynamoDB + Streamlit)

Daily pipeline:
- Airflow (local via Docker) extracts daily weather data (Open-Meteo),
- aggregates daily + monthly metrics,
- upserts results into DynamoDB.

Dashboard:
- Streamlit (Hugging Face Space) reads DynamoDB and shows:
  - daily temps for current month
  - monthly mean temps for last 12 months

## Run Airflow locally
1) Copy `.env.example` → `.env` and fill AWS keys + location
2) `cd airflow`
3) `docker compose up`
4) Open Airflow UI: http://localhost:8080 (admin / admin)
5) Trigger `climate_daily_dag`

## Deploy Streamlit on Hugging Face
- Use `app/` as the Space repo content
- Set the same env vars in Space secrets:
  - AWS_REGION, DDB_TABLE, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, LOCATION_ID



docker exec -it airflow_demo bash
airflow users create \
  --username admin \
  --password admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@example.com
