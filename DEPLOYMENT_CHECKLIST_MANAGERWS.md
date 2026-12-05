# ManagerWS — Render deployment checklist

## Production service

- Render service: ManagerWs-
- Source branch: main
- Runtime: Docker using the root Dockerfile
- Production database: Neon PostgreSQL project ManagerWS
- Region: Ohio
- Health endpoint: /health
- Database readiness endpoint: /ready

Do not connect the feature branch to the production service.

## Required production environment variables

Set values directly in Render → ManagerWs- → Environment. Do not commit or share secrets.

- FLASK_ENV=production
- APP_ENV=production
- AUTO_CREATE_DB=false
- SECRET_KEY — unique high-entropy secret
- DATABASE_URL — production Neon PostgreSQL connection
- REDIS_URL — shared Redis-compatible storage for rate limiting
- PUBLIC_BASE_URL — canonical HTTPS address
- BASIC_DEMO_DAYS=7
- EMAIL_PROVIDER=resend
- RESEND_API_KEY
- EMAIL_FROM — sender on a verified Resend domain
- RECURRENTE_WEBHOOK_SECRET
- RECURRENTE_PRODUCT_PRO_ID
- RECURRENTE_PRODUCT_BUSINESS_ID
- RECURRENTE_PRODUCT_ENTERPRISE_ID
- TURNSTILE_SITE_KEY
- TURNSTILE_SECRET_KEY
- TURNSTILE_EXPECTED_HOSTNAME — the actual production hostname
- TURNSTILE_ENFORCED=false until both keys and hostname have been validated end to end

## Separate manual QA service

Recommended service name: ManagerWS-Staging
Branch: fix/register-company-creation
Plan: Free (testing only)
Region: Ohio
Database: separate Neon project ManagerWS-Staging, database managerws_staging
Runtime: Docker
- APP_ENV=staging
- FLASK_ENV=production
- AUTO_CREATE_DB=true
- ALLOW_STAGING_SCHEMA_BOOTSTRAP=true
- SECRET_KEY — a new staging-only random secret
- DATABASE_URL — staging-only Neon connection string
- REDIS_URL may be omitted for a single-instance staging service; this enables only in-process rate limiting, not production-equivalent distributed limits.
- PUBLIC_BASE_URL — staging service URL
- EMAIL_PROVIDER=resend plus a staging-capable RESEND_API_KEY and verified EMAIL_FROM (or dedicated SMTP credentials)
- TURNSTILE_ENFORCED=false until the staging hostname has been added to the Turnstile site configuration

Do not reuse production database, session secret, Redis, or payment credentials in staging. Use separate Recurrente test resources or keep checkout disabled during registration QA.

The staging bootstrap creates tables only in its isolated database. Never set ALLOW_STAGING_SCHEMA_BOOTSTRAP=true on the production service.

## Registration and password QA

1. /health responds and /ready confirms PostgreSQL access.
2. Register a new test company and verify a seven-day Basic/Gratis trial is stored for the organization.
3. Confirm terms/privacy acceptance is written to the audit log.
4. Verify the email reaches a controlled mailbox.
5. Verify email confirmation enables login.
6. Register a duplicate username/email and confirm no duplicate organization is created.
7. Change the password from Security and sign in with the new password.
8. Request password recovery, use the one-time email link, and sign in using the new password.
9. Verify a failed email delivery leaves the organization created but unverified.
10. Test two organizations and prove one cannot read the other's records.

## Production migration gate

- Take and verify a backup before schema changes.
- Compare Neon schema with SQLAlchemy models, including columns, types, defaults, indexes, sequences, triggers and constraints.
- migrations/ does not yet contain versioned Alembic revisions.
- Do not run db.create_all() or historical SQL scripts against production.
- Build and review the migration chain on a disposable staging environment first.

## Recurrente release gate

- Confirm hosted checkout links and exact Recurrente product IDs.
- Configure webhook URL as https://YOUR-DOMAIN/webhooks/recurrente.
- Store the endpoint signing secret in Render.
- Test valid and invalid signatures, duplicate events, wrong amounts, payment failures, cancellation, and reactivation.
- Do not declare live payment verification based on mocked tests alone.

## Hosting recommendation

Render Free is suitable for staging and manual QA only. The production service is currently Free and may spin down when idle. Upgrade the production web service compute plan separately when you need always-on service availability and more predictable response times. The production service and staging service must remain separate.
