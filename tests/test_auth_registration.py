"""Functional authentication and company-registration tests using isolated SQLite."""
import os
from unittest.mock import patch
from urllib.parse import urlparse

# Import the Flask app against an isolated in-memory database, never production.
os.environ.pop("FLASK_ENV", None)
os.environ["DATABASE_URL"] = "sqlite:////tmp/managerws_auth_registration_tests.sqlite"
os.environ["AUTO_CREATE_DB"] = "true"
os.environ["SECRET_KEY"] = "managerws-auth-test-secret"
os.environ["REDIS_URL"] = "memory://"

import app as managerws  # noqa: E402


class TestAuthRegistration:
    def setup_method(self):
        managerws.app.config.update(
            TESTING=True,
            WTF_CSRF_ENABLED=False,
            WTF_CSRF_CHECK_DEFAULT=False,
        )
        with managerws.app.app_context():
            managerws.db.session.remove()
            managerws.db.drop_all()
            managerws.db.create_all()
        managerws.limiter.enabled = False
        self.client = managerws.app.test_client()

    def register(self, username="empresa_demo", email="demo@example.com"):
        return self.client.post(
            "/register",
            data={
                "username": username,
                "email": email,
                "password": "CorrectHorseBattery!27",
                "organization_name": "Empresa Demo",
                "business_type": "distributor",
                "currency": "GTQ",
                "accept_terms": "yes",
            },
        )

    def test_registration_requires_terms_and_privacy_acceptance(self):
        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(
            managerws, "send_email"
        ) as send_email:
            response = self.client.post(
                "/register",
                data={
                    "username": "empresa_demo",
                    "email": "demo@example.com",
                    "password": "CorrectHorseBattery!27",
                    "organization_name": "Empresa Demo",
                    "business_type": "distributor",
                    "currency": "GTQ",
                },
            )

        assert response.status_code == 302
        assert send_email.call_count == 0
        with managerws.app.app_context():
            assert managerws.User.query.count() == 0
            assert managerws.Organization.query.count() == 0
            assert managerws.Subscription.query.count() == 0

    def test_registration_persists_company_when_email_provider_is_not_configured(self):
        with patch.object(managerws, "email_provider_configured", return_value=False), patch.object(
            managerws, "send_email"
        ) as send_email:
            response = self.register()

        assert response.status_code == 302
        assert send_email.call_count == 0
        with managerws.app.app_context():
            assert managerws.User.query.count() == 1
            assert managerws.Organization.query.count() == 1
            assert managerws.Membership.query.count() == 1
            assert managerws.EmailVerificationToken.query.count() == 1
            user = managerws.User.query.filter_by(email="demo@example.com").one()
            assert user.email_verified is False

    def test_registration_persists_company_when_email_provider_rejects_message(self):
        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(
            managerws, "send_email", return_value=False
        ):
            response = self.register()

        assert response.status_code == 302
        with managerws.app.app_context():
            # Email delivery is external: it can fail after the company transaction commits.
            # The owner can request a new verification message without losing the company.
            assert managerws.User.query.count() == 1
            assert managerws.Organization.query.count() == 1
            assert managerws.Membership.query.count() == 1
            assert managerws.EmailVerificationToken.query.count() == 1
            assert managerws.AuditLog.query.filter_by(action="USER_REGISTERED").count() == 1

    def test_register_creates_user_company_and_owner_membership_then_login_after_verification(self):
        # Simulate the PostgreSQL composite FK fk_audit_org_actor. It forces the
        # owner membership to be inserted before the registration audit row.
        with managerws.app.app_context():
            managerws.db.session.execute(managerws.text("""
                CREATE TRIGGER enforce_audit_membership_before_insert
                BEFORE INSERT ON audit_log
                WHEN NEW.organization_id IS NOT NULL AND NEW.actor_user_id IS NOT NULL
                  AND NOT EXISTS (
                    SELECT 1 FROM membership
                    WHERE organization_id = NEW.organization_id
                      AND user_id = NEW.actor_user_id
                  )
                BEGIN
                    SELECT RAISE(ABORT, 'fk_audit_org_actor');
                END;
            """))
            managerws.db.session.commit()

        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(managerws, "send_email", return_value=True) as send_email:
            response = self.register()

        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")
        assert send_email.call_count == 1

        with managerws.app.app_context():
            user = managerws.User.query.filter_by(email="demo@example.com").one()
            organization = managerws.Organization.query.filter_by(name="Empresa Demo").one()
            membership = managerws.Membership.query.filter_by(
                user_id=user.id, organization_id=organization.id
            ).one()
            token_row = managerws.EmailVerificationToken.query.filter_by(user_id=user.id).one()
            assert user.email_verified is False
            assert user.is_active is True
            assert membership.role == "owner"
            assert membership.is_active is True
            assert organization.currency == "GTQ"
            assert organization.business_type == "distributor"
            assert token_row.used_at is None
            assert token_row.expires_at > managerws.utcnow()
            demo = managerws.Subscription.query.filter_by(organization_id=organization.id).one()
            assert demo.plan == "Gratis"
            assert demo.status == "trialing"
            assert demo.amount == managerws.Decimal("0.00")
            assert demo.current_period_end == demo.trial_end
            assert demo.trial_end > managerws.utcnow()
            assert demo.metadata_json["trial_type"] == "basic_demo"
            assert demo.metadata_json["auto_charge"] is False
            assert managerws.AuditLog.query.filter_by(action="TERMS_PRIVACY_ACCEPTED").count() == 1
            assert managerws.AuditLog.query.filter_by(action="BASIC_DEMO_STARTED").count() == 1

        # An unverified account must not establish a session.
        blocked = self.client.post(
            "/login",
            data={"username": "empresa_demo", "password": "CorrectHorseBattery!27"},
        )
        assert blocked.status_code == 200
        assert b"Verifica tu correo" in blocked.data

        # Consume the actual verification URL sent by the mocked mail provider.
        email_body = send_email.call_args.args[2]
        verification_url = email_body.splitlines()[2]
        verification_path = urlparse(verification_url).path
        verified = self.client.get(verification_path)
        assert verified.status_code == 302

        with managerws.app.app_context():
            user = managerws.User.query.filter_by(email="demo@example.com").one()
            assert user.email_verified is True

        logged_in = self.client.post(
            "/login",
            data={"username": "empresa_demo", "password": "CorrectHorseBattery!27"},
        )
        assert logged_in.status_code == 302
        dashboard = self.client.get("/dashboard")
        assert dashboard.status_code == 200

    def test_duplicate_registration_does_not_create_another_company(self):
        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(managerws, "send_email", return_value=True):
            self.register()
            duplicate = self.register(username="otra_empresa")

        assert duplicate.status_code == 302
        with managerws.app.app_context():
            assert managerws.User.query.count() == 1
            assert managerws.Organization.query.count() == 1
            assert managerws.Membership.query.count() == 1

    def test_expired_verification_can_be_resent_without_exposing_account_existence(self):
        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(managerws, "send_email", return_value=True):
            self.register()

        with managerws.app.app_context():
            user = managerws.User.query.filter_by(email="demo@example.com").one()
            old_token = managerws.EmailVerificationToken.query.filter_by(user_id=user.id).one()
            old_token.expires_at = managerws.utcnow() - managerws.timedelta(days=1)
            managerws.db.session.commit()

        with patch.object(managerws, "email_provider_configured", return_value=True), patch.object(managerws, "send_email", return_value=True) as send_email:
            resent = self.client.post(
                "/resend-verification",
                data={"email": "demo@example.com"},
                follow_redirects=True,
            )
            unknown = self.client.post(
                "/resend-verification",
                data={"email": "unknown@example.com"},
                follow_redirects=True,
            )

        assert resent.status_code == 200
        assert unknown.status_code == 200
        assert b"Si la cuenta existe y necesita verificacion" in resent.data or b"Si la cuenta existe y necesita verificaci" in resent.data
        assert send_email.call_count == 1

        with managerws.app.app_context():
            tokens = managerws.EmailVerificationToken.query.order_by(
                managerws.EmailVerificationToken.id.asc()
            ).all()
            assert len(tokens) == 2
            assert tokens[0].used_at is not None
            assert tokens[1].used_at is None
            assert tokens[1].expires_at > managerws.utcnow()

    def create_active_user(self, email="reset@example.com"):
        user = managerws.User(
            username="reset_user",
            email=email,
            password=managerws.generate_password_hash(
                "CorrectHorseBattery!27", method="pbkdf2:sha256:600000"
            ),
            role="owner",
            is_active=True,
            email_verified=True,
        )
        organization = managerws.Organization(
            name="Password Test Org",
            slug="password-test-org",
            business_type="lender",
            currency="GTQ",
        )
        with managerws.app.app_context():
            managerws.db.session.add_all([user, organization])
            managerws.db.session.flush()
            managerws.db.session.add(managerws.Membership(
                user_id=user.id,
                organization_id=organization.id,
                role="owner",
                is_active=True,
            ))
            managerws.db.session.commit()
            return user.id

    def test_authenticated_user_can_change_password_after_confirming_current_password(self):
        user_id = self.create_active_user()
        with self.client.session_transaction() as session:
            session["user_id"] = user_id
            session["organization_id"] = 1

        rejected = self.client.post(
            "/change-password",
            data={
                "current_password": "WrongCurrentPassword!27",
                "new_password": "NewCorrectHorseBattery!38",
                "confirm_password": "NewCorrectHorseBattery!38",
            },
        )
        assert rejected.status_code == 302
        with managerws.app.app_context():
            user = managerws.db.session.get(managerws.User, user_id)
            assert managerws.check_password_hash(user.password, "CorrectHorseBattery!27")

        changed = self.client.post(
            "/change-password",
            data={
                "current_password": "CorrectHorseBattery!27",
                "new_password": "NewCorrectHorseBattery!38",
                "confirm_password": "NewCorrectHorseBattery!38",
            },
        )
        assert changed.status_code == 302
        assert changed.headers["Location"].endswith("/login")
        with managerws.app.app_context():
            user = managerws.db.session.get(managerws.User, user_id)
            assert managerws.check_password_hash(user.password, "NewCorrectHorseBattery!38")

    def test_password_reset_sends_link_and_updates_password(self):
        self.create_active_user()
        with patch.object(managerws, "send_email", return_value=True) as send_email:
            response = self.client.post(
                "/forgot-password",
                data={"email": "reset@example.com"},
            )

        assert response.status_code == 302
        assert send_email.call_count == 1
        reset_body = send_email.call_args.args[2]
        reset_url = reset_body.splitlines()[2]
        reset_path = urlparse(reset_url).path
        assert self.client.get(reset_path).status_code == 200
        updated = self.client.post(
            reset_path,
            data={"password": "NewCorrectHorseBattery!38"},
        )
        assert updated.status_code == 302

        with managerws.app.app_context():
            user = managerws.User.query.filter_by(email="reset@example.com").one()
            assert managerws.check_password_hash(
                user.password, "NewCorrectHorseBattery!38"
            )
            token_rows = managerws.PasswordResetToken.query.filter_by(
                user_id=user.id
            ).all()
            assert len(token_rows) == 1
            assert token_rows[0].used_at is not None

    def test_failed_password_reset_email_keeps_previous_token_valid(self):
        user_id = self.create_active_user()
        old_secret = "existing-valid-reset-secret"
        with managerws.app.app_context():
            managerws.db.session.add(managerws.PasswordResetToken(
                user_id=user_id,
                token_hash=managerws.generate_password_hash(
                    old_secret, method="pbkdf2:sha256:600000"
                ),
                expires_at=managerws.utcnow() + managerws.timedelta(minutes=20),
            ))
            managerws.db.session.commit()

        with patch.object(managerws, "send_email", return_value=False):
            response = self.client.post(
                "/forgot-password",
                data={"email": "reset@example.com"},
            )

        assert response.status_code == 302
        with managerws.app.app_context():
            tokens = managerws.PasswordResetToken.query.filter_by(
                user_id=user_id
            ).all()
            assert len(tokens) == 1
            assert tokens[0].used_at is None

        old_token = managerws.make_token(
            {"uid": user_id, "secret": old_secret}, "password-reset"
        )
        assert self.client.get(f"/reset-password/{old_token}").status_code == 200
