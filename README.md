# ManagerWS

ManagerWS is a multi-tenant SaaS platform for credit portfolios, collections, customer records, and business operations.

## Runtime architecture

- Application: Flask + SQLAlchemy, packaged with Docker.
- Hosting: Render Web Service, linked to this GitHub repository. Production deploys from main.
- Database: Neon PostgreSQL, private schema managerws.
- Rate limiting: Redis-compatible service via REDIS_URL.
- Transactional email: Resend HTTP API or SMTP. Resend is recommended for Render Free.
- Subscriptions: Recurrente hosted checkout links and signed webhook at /webhooks/recurrente.
- Bot protection: Cloudflare Turnstile, controlled by TURNSTILE_ENFORCED.

Do not assume that a successful Docker deploy proves that PostgreSQL, email, Recurrente, or registration are functioning. Verify each dependency independently.

## Core capabilities

- Organization + Membership multi-tenancy with organization-scoped data access.
- Password hashing, email verification, password recovery, CSRF protection, rate limiting, and audit logging.
- Credit schedules, payment allocations, cash operations, collection workflows, and an auditable ledger.
- Recurrente subscription activation from verified, idempotently processed webhook events.
- Plan-gated financial analytics:
  - Pro: portfolio, recovery, outstanding balances, and six-month collection trends.
  - Business: Pro analytics plus overdue aging and largest outstanding exposures.
  - Enterprise: Business analytics plus scheduled installments in 30/60/90-day windows.
- The financial analytics module is deterministic and calculated from records belonging to the active organization. It does not yet call an external LLM.

## Financial analytics access

The /analisis-financiero route requires:
1. An authenticated user.
2. The reports.read permission in the active organization.
3. A current Pro, Business, or Enterprise subscription.

The Basic/Gratis tier does not include the premium analysis module.

## Local development

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-dev.txt
    export AUTO_CREATE_DB=true
    export DATABASE_URL=sqlite:///managerws_gt.db
    python app.py

Run checks:

    python -m py_compile app.py financial.py financial_analytics.py
    python -m pytest -q

## Production configuration

Configure secrets only in Render environment variables. See DEPLOYMENT_CHECKLIST_MANAGERWS.md.

Minimum production settings include:

- FLASK_ENV=production
- AUTO_CREATE_DB=false
- SECRET_KEY
- DATABASE_URL pointing to the intended Neon PostgreSQL database
- REDIS_URL
- PUBLIC_BASE_URL
- EMAIL_PROVIDER=resend, RESEND_API_KEY, and EMAIL_FROM
- RECURRENTE_WEBHOOK_SECRET and the three configured Recurrente product IDs
- Turnstile site/secret keys and a verified hostname before enforcement is enabled

Never put production secrets, database URLs, customer exports, or local SQLite files in Git.

## Database migration safety

migrations/ still does not contain a complete, versioned Alembic environment. Historical SQL files are not a verified automatic migration chain. Do not run flask db upgrade, db.create_all(), or historical SQL against production as a shortcut. Back up the database, compare the actual managerws schema to the ORM, and test reviewed migrations on isolated staging first.

## Operational endpoints

- GET /health: HTTP process liveness.
- GET /ready: database readiness check.

Configure Render's liveness check to /health; separately monitor /ready to detect database connectivity issues.

## Release discipline

- Work on feature branches.
- Require CI tests to pass before merging to main.
- Render production must deploy only from main.
- Do not test signup, migrations, or payments against production data.
- Verify signed Recurrente webhook delivery and email confirmation in a separate staging environment before declaring a release production-ready.
