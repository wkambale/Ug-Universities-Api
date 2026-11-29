# Operations runbook

This runbook documents monitoring, backups, database restoration testing, credential rotation, and incident response procedures for operating African Universities API.

## Health monitoring and probes

| Probe | Endpoint | Expected healthy response | Failure action |
| --- | --- | --- | --- |
| Liveness | `GET /health` | `200 OK` JSON | Restart unhealthy container revision |
| Readiness | `GET /ready` | `200 OK` (verifies `SELECT 1` against PostgreSQL) | Stop routing traffic; inspect Cloud SQL connectivity |
| Synthetic check | `GET /api/v1/stats/countries` | `200 OK` with `ETag` and `countries_in_scope: 54` | Trigger availability alert |

Configure Cloud Monitoring uptime checks against `/health` and `/ready` every 60 seconds from at least two geographic regions.

## Alerting thresholds

- **5xx error rate**: Alert if HTTP 5xx exceeds 1% of requests over a 5-minute window.
- **Latency**: Alert if p95 latency on `/api/v1/institutions` or `/api/v1/domains/lookup` exceeds 500 ms over 5 minutes.
- **Readiness failures**: Alert immediately on two consecutive `503` responses from `/ready`.
- **Admin authentication failures**: Alert on bursts of `event="admin_auth_denied"` entries in structured logs (`african_universities.audit`), indicating brute-force attempts or misconfigured automation.

## Structured logs and administrative audit trail

In `ENVIRONMENT=production`, every request emits structured JSON logs with `request_id` (`X-Request-ID`), method, path, status code, and duration. Administrative write authentication attempts emit dedicated audit events (`admin_auth_granted` or `admin_auth_denied`) including `method`, `path`, `client_ip`, and `request_id` without ever recording `Authorization` headers or bearer token values.

## Database backups and tested restoration

### Automated Cloud SQL backups

Enable automated daily Cloud SQL backups with point-in-time recovery (PITR) and at least 14 days of retention.

### Logical dump backups (`scripts/backup_db.sh`)

Run logical custom-format backups before major data migrations or releases:

```bash
DATABASE_URL="postgresql://user:pass@host:5432/universities" ./scripts/backup_db.sh ./backups
```

The script writes a `0600`-permission `.dump` archive and a matching `.sha256` manifest.

### Verified restoration (`scripts/restore_db.sh`)

Test restoration quarterly against a staging database (never restore directly over production without taking a fresh pre-restore backup first):

```bash
DATABASE_URL="postgresql://user:pass@staging-host:5432/universities_restore_test" \
  ./scripts/restore_db.sh ./backups/africa-universities-YYYYMMDDTHHMMSSZ.dump --confirm
```

After restoration, verify row counts and readiness:

```bash
curl -fsS "http://staging-host/ready"
curl -fsS "http://staging-host/api/v1/stats/countries"
```

## Performance benchmarking

Run the repeatable in-process benchmark script before major query or schema changes to catch regressions in pagination, search, domain lookup, geo radius, and export latency:

```bash
python scripts/benchmark_api.py
```

## Admin token rotation

1. Generate a new 48-byte random token and add it as a new Secret Manager version on `aua-admin-token`.
2. Deploy a new Cloud Run revision referencing the new secret version.
3. Update authorized maintenance pipelines to use the new token.
4. Disable the previous Secret Manager version once verified.

## Incident response checklist

1. **Triage**: Identify scope (full outage, database connectivity, elevated 5xx, rate-limit exhaustion, or data integrity issue) using Cloud Logging filtered by `X-Request-ID`.
2. **Mitigate**: Roll back to the last known good Cloud Run revision or restore from a verified backup if data corruption occurred.
3. **Verify**: Confirm `/health`, `/ready`, and `/api/v1/stats/countries` return `200 OK` with expected counts.
4. **Post-incident review**: Record root cause, timeline, and follow-up preventive test cases in a GitHub issue.
