# ManagerWS

ManagerWS is a multi-tenant SaaS platform for credit portfolios, collections, customer records, and business operations.

## Runtime architecture

- Application: Flask + SQLAlchemy, packaged with Docker.
- Production hosting: Render Web Service from GitHub main.
- Production database: Neon PostgreSQL.
- Rate limiting: shared Redis-compatible service in production.
- Transactional email: Resend HTTP API or SMTP.
- Subscriptions: Recurrente hosted checkout links and signed webhook at /webhooks/recurrente.
- Bot protection: Cloudflare Turnstile, controlled by TURNSTILE_ENFORCED.

Production and staging must use separate Render services and separate database projects. Never point staging at the production Neon database.

## Registration and onboarding

Every newly registered company receives a seven-day Basic/Gratis demonstration:

- One trial per organization, not per employee/member.
- No card is required.
- The trial does not auto-charge or convert into a paid plan.
- The trial period is stored on the organization's Subscription record and audited.
- After seven days, sign-in remains available and the organization is directed to select a paid plan to continue using subscription-protected operations.

New registrations require acceptance of the Terms of Service and Privacy Policy. The accepted document versions are recorded in the audit log.

## Account security

- Passwords are stored as salted password hashes, not in clear text.
- Users can change their password from the Security section while signed in.
- Users who forgot a password can request a time-limited recovery link by email.
- Email verification is required before login.
- Registration commits the organization and owner membership before attempting external email delivery; an email outage does not delete the organization.

## Core capabilities

- Organization + Membership multi-tenancy with organization-scoped data access.
- Password hashing, email verification, password recovery, CSRF protection, rate limiting, and audit logging.
- Credit schedules, payment allocations, cash operations, collection workflows, and an auditable ledger.
- Recurrente subscription activation from verified, idempotently processed webhook events. One-time payments are rejected; exact recurring product IDs and URLs are required, and a valid recurring purchase can convert the no-card Basic demo in place.
- Plan-gated financial analytics:
  - Pro: portfolio, recovery, outstanding balances, and six-month collection trends.
  - Business: Pro analytics plus overdue aging and largest outstanding exposures.
  - Enterprise: Business analytics plus scheduled installments in 30/60/90-day windows.
- Financial analytics are deterministic and calculated using records belonging to the active organization. They do not currently send financial or customer records to Hugging Face or another external LLM.

## Production configuration

The target application runtime is Vercel with Neon PostgreSQL. Configure production secrets only in Vercel project environment variables; keep Render only for the existing Redis-compatible Key Value service until it is replaced. See DEPLOYMENT_CHECKLIST_MANAGERWS.md.

Minimum production settings:
- FLASK_ENV=production
- APP_ENV=production
- AUTO_CREATE_DB=false
- SECRET_KEY
- DATABASE_URL pointing to the production Neon PostgreSQL project
- REDIS_URL
- PUBLIC_BASE_URL
- EMAIL_PROVIDER=resend, RESEND_API_KEY, and EMAIL_FROM (or complete SMTP credentials)
- RECURRENTE_WEBHOOK_SECRET and the three configured Recurrente product IDs
- Turnstile site/secret keys and a verified hostname before enforcement is enabled

## Staging configuration

Staging must use a separate Neon project and a separate Render Web Service. It may use a single-process in-memory rate limiter. ALLOW_STAGING_SCHEMA_BOOTSTRAP=true is restricted to APP_ENV=staging and must never be set on the production service. The initial staging schema is created from SQLAlchemy metadata only; it is not a replacement for the full production migration review.

## Database migration safety

migrations/ still does not contain a complete, versioned Alembic environment. Historical SQL files are not a verified automatic migration chain. Do not run flask db upgrade, db.create_all(), or historical SQL against production as a shortcut. Back up the database, compare the actual schema to the ORM, and test reviewed migrations on isolated staging first.

## Legal documents and software ownership

The service terms grant customers only a limited, non-transferable right to use the SaaS. They prohibit unauthorized copying, cloning, reverse engineering, resale, distribution, and sublicensing, subject to exceptions that mandatory law does not permit restricting. The repository contains a proprietary notice. Have a Guatemalan attorney verify the actual rights-holder identity, privacy disclosures, contract clauses, and remedies before public commercial launch.

## Operational endpoints

- GET /health: HTTP process liveness.
- GET /ready: database readiness check.

Configure Render's health check to /health and separately monitor /ready.

## Release discipline

- Work on feature branches.
- Require CI tests to pass before merging to main.
- Render production deploys only from main.
- Never test signup, migrations, or payments against production data.
- Verify signed Recurrente webhook delivery and email verification in staging before declaring a release ready.
