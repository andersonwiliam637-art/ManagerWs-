# ManagerWS — Render deployment checklist

## Current service

- Render service: ManagerWs-
- Runtime: Docker using the root Dockerfile
- Repository: andersonwiliam637-art/ManagerWs-
- Production branch: main
- Health endpoint: /health
- Database readiness endpoint: /ready
- Database platform: Neon PostgreSQL, schema managerws

Do not connect a staging branch to the production Render service. The Render service is configured for automatic deploys from main.

## Required Render environment variables

Set values directly in Render → ManagerWS → Environment. Do not commit or share secrets.

- FLASK_ENV=production
- AUTO_CREATE_DB=false
- SECRET_KEY — unique high-entropy secret
- DATABASE_URL — the intended Neon PostgreSQL connection
- REDIS_URL — shared Redis-compatible storage for rate limiting
- PUBLIC_BASE_URL — canonical HTTPS address of ManagerWS
- EMAIL_PROVIDER=resend
- RESEND_API_KEY
- EMAIL_FROM — sender on a verified Resend domain
- RECURRENTE_WEBHOOK_SECRET
- RECURRENTE_PRODUCT_PRO_ID
- RECURRENTE_PRODUCT_BUSINESS_ID
- RECURRENTE_PRODUCT_ENTERPRISE_ID
- TURNSTILE_SITE_KEY
- TURNSTILE_SECRET_KEY
- TURNSTILE_EXPECTED_HOSTNAME — must match the actual domain that serves the registration page
- TURNSTILE_ENFORCED=false until both keys and hostname have been validated end to end

Optional capacity settings: DB_POOL_SIZE and DB_MAX_OVERFLOW.

For Render Free, use Resend's HTTPS API rather than SMTP delivery on ports 25, 465, or 587; Render documents outbound SMTP port restrictions for Free web services.

## Registration release gate

1. Open /health and confirm the process responds.
2. Open /ready and confirm PostgreSQL is reachable.
3. Verify Turnstile host and secret configuration before setting TURNSTILE_ENFORCED=true.
4. Verify Resend accepts a message to a controlled test mailbox.
5. Test signup with a new test email and confirm the Organization, User, Membership, verification token, and audit record are committed.
6. Simulate email provider failure and confirm the company remains created and verification can be resent.
7. Test duplicate email/username rejection.
8. Test isolation across two staging organizations.

## Database migration gate

- Take and verify a backup before schema changes.
- Compare Neon schema managerws with the SQLAlchemy models.
- migrations/ does not yet contain versioned Alembic revisions.
- Do not run db.create_all() or historical SQL scripts against production.
- Build and review a migration chain on an isolated staging branch first.

## Recurrente release gate

- Hosted checkout links in app.py must match the intended plans.
- Configure the webhook URL as https://YOUR-DOMAIN/webhooks/recurrente.
- Configure the signing secret in Render.
- Verify the exact Recurrente product IDs for Pro, Business, and Enterprise.
- Test valid signatures, invalid signatures, duplicate event delivery, wrong amounts, payment failure, cancellation, and reactivation.
- Do not claim live payment verification from mocked unit tests alone.

## Hosting recommendation

Render Free spins down after inactivity and has an ephemeral filesystem. ManagerWS must keep business records in Neon, not local files or SQLite. Use a paid Render compute instance when the application needs always-on availability, predictable response times, or a persistent disk. Upgrading the web service's compute plan is separate from upgrading the workspace plan.
