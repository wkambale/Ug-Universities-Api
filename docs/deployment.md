# Deployment guide (Google Cloud Run and Cloud SQL)

This guide covers repeatable deployment of African Universities API on Google Cloud Run backed by Cloud SQL for PostgreSQL 15 and Google Secret Manager without premature distributed infrastructure.

## Architecture overview

- **Compute**: Google Cloud Run (container built from `Dockerfile`, running non-root user `app` on `${PORT}`).
- **Database**: Cloud SQL for PostgreSQL 15 connected via Unix socket or private VPC connector (`DATABASE_URL=postgresql+asyncpg://...`).
- **Secrets**: Google Secret Manager injecting `DATABASE_URL`, `ADMIN_TOKEN`, and `SECRET_KEY` as environment variables at runtime. Never commit secrets into the repository or container image.
- **Caching**: HTTP `ETag`, `Cache-Control`, and `If-None-Match` (`304 Not Modified`) headers served directly by `ConditionalCacheMiddleware` behind Cloud Load Balancing or Cloud CDN.

## 1. Provision Cloud SQL and Secret Manager

Create dedicated least-privilege database credentials (separate migration user vs application read/write role where practical) and store runtime secrets in Secret Manager:

```bash
gcloud secrets create aua-database-url --replication-policy="automatic"
gcloud secrets create aua-admin-token --replication-policy="automatic"
gcloud secrets create aua-secret-key --replication-policy="automatic"
```

Ensure `ADMIN_TOKEN` and `SECRET_KEY` are each at least 24 random characters (recommended: 48+ bytes generated via `python -c "import secrets; print(secrets.token_urlsafe(48))"`). Application startup fails closed in `ENVIRONMENT=production` if weak or placeholder values are detected.

## 2. Build and push the container image

```bash
PROJECT_ID="your-gcp-project"
REGION="europe-west1"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/africa-universities/api:$(git rev-parse --short HEAD)"

docker build --platform linux/amd64 -t "${IMAGE}" .
docker push "${IMAGE}"
```

## 3. Run database migrations and data ingestion

Run Alembic migrations and idempotent ingestion as a Cloud Run Job (or from an authorized VPC bastion) before shifting live traffic:

```bash
alembic upgrade head
python scripts/seed.py
python scripts/ingest_data.py
```

Both `scripts/seed.py` and `scripts/ingest_data.py` are idempotent and preserve permanent `AUA-*` identifiers across reruns.

## 4. Deploy to Cloud Run

```bash
gcloud run deploy africa-universities-api \
  --image "${IMAGE}" \
  --region "${REGION}" \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --min-instances 0 \
  --max-instances 10 \
  --cpu 1 \
  --memory 512Mi \
  --concurrency 80 \
  --set-env-vars "ENVIRONMENT=production,UVICORN_WORKERS=2,CORS_ORIGINS=https://wkambale.github.io" \
  --set-secrets "DATABASE_URL=aua-database-url:latest,ADMIN_TOKEN=aua-admin-token:latest,SECRET_KEY=aua-secret-key:latest"
```

## 5. Post-deployment verification

Verify health, readiness, caching headers, and security headers immediately after rollout:

```bash
SERVICE_URL="$(gcloud run services describe africa-universities-api --region "${REGION}" --format='value(status.url)')"

curl -fsS "${SERVICE_URL}/health"
curl -fsS "${SERVICE_URL}/ready"
curl -fsSI "${SERVICE_URL}/api/v1/stats/countries" | grep -iE "etag|cache-control|x-request-id|strict-transport-security"
```

## 6. Rollback procedure

If post-deployment checks fail or error rates rise, route 100% of traffic back to the previous healthy Cloud Run revision:

```bash
gcloud run services update-traffic africa-universities-api \
  --region "${REGION}" \
  --to-revisions="PREVIOUS_REVISION_NAME=100"
```

Database schema migrations are designed to be additive within `v1`. If a schema rollback is required, verify backup availability first and run `alembic downgrade -1` in a controlled maintenance window.
