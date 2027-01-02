from sqlalchemy.exc import IntegrityError
from sqlalchemy import update

from app.database.database import SessionLocal
from app.models.email_account import EmailAccount
from app.models.email_report import EmailReport
from app.models.user import User
from app.security.token_encryption import (
    ENCRYPTED_PREFIX,
    decrypt_token,
    encrypt_token,
)


class DatabaseService:

    # ============================================================
    # EMAIL REPORTS
    # ============================================================

    def get_gmail_report(
        self,
        user_id,
        gmail_account_email,
        gmail_message_id,
        rfc_message_id=None,
        sender=None,
    ):
        db = SessionLocal()

        try:
            account_email = gmail_account_email.strip().lower()

            # First look for an exact Gmail identity match.
            report = (
                db.query(EmailReport)
                .filter(
                    EmailReport.user_id == user_id,
                    EmailReport.gmail_account_email == account_email,
                    EmailReport.gmail_message_id == gmail_message_id,
                )
                .first()
            )

            # Backfill an older report only when the user has one
            # connected email account. This avoids assigning a
            # historical report to the wrong mailbox.
            if report is None and rfc_message_id and sender:
                account_count = (
                    db.query(EmailAccount)
                    .filter(EmailAccount.user_id == user_id)
                    .count()
                )

                if account_count == 1:
                    legacy_report = (
                        db.query(EmailReport)
                        .filter(
                            EmailReport.user_id == user_id,
                            EmailReport.message_id == rfc_message_id,
                            EmailReport.sender == sender,
                            EmailReport.gmail_message_id.is_(None),
                        )
                        .order_by(EmailReport.id.asc())
                        .first()
                    )

                    if legacy_report:
                        legacy_report.gmail_message_id = gmail_message_id
                        legacy_report.gmail_account_email = account_email

                        db.commit()
                        db.refresh(legacy_report)

                        report = legacy_report

            if report is None:
                return None

            return {
                "id": report.id,
                "analysis_json": report.analysis_json,
            }

        finally:
            db.close()

    def save_report(
        self,
        user_id,
        email,
        result,
        report_path,
        gmail_message_id=None,
        gmail_account_email=None,
        analysis_json=None,
    ):
        db = SessionLocal()

        account_email = (
            gmail_account_email.strip().lower()
            if gmail_account_email
            else None
        )

        previous_report_path = None

        try:
            report = None

            if gmail_message_id and account_email:
                report = (
                    db.query(EmailReport)
                    .filter(
                        EmailReport.user_id == user_id,
                        EmailReport.gmail_account_email == account_email,
                        EmailReport.gmail_message_id == gmail_message_id,
                    )
                    .first()
                )

            if report is None:
                report = EmailReport(
                    user_id=user_id,
                    sender=email.get("from", ""),
                    message_id=email.get("message_id"),
                    gmail_message_id=gmail_message_id,
                    gmail_account_email=account_email,
                    body=email.get("body", ""),
                    risk_level=result["risk_level"],
                    total_score=result["total_score"],
                    report_path=report_path,
                    analysis_json=analysis_json,
                )
                db.add(report)

            else:
                previous_report_path = report.report_path

                report.sender = email.get("from", "")
                report.message_id = email.get("message_id")
                report.body = email.get("body", "")
                report.risk_level = result["risk_level"]
                report.total_score = result["total_score"]
                report.report_path = report_path
                report.analysis_json = analysis_json

            db.commit()
            db.refresh(report)

            if previous_report_path == report_path:
                previous_report_path = None

            return {
                "id": report.id,
                "report_path": report.report_path,
                "previous_report_path": previous_report_path,
            }

        except IntegrityError:
            db.rollback()

            # Another request may have saved this Gmail message first.
            if gmail_message_id and account_email:
                existing = (
                    db.query(EmailReport)
                    .filter(
                        EmailReport.user_id == user_id,
                        EmailReport.gmail_account_email == account_email,
                        EmailReport.gmail_message_id == gmail_message_id,
                    )
                    .first()
                )

                if existing:
                    return {
                        "id": existing.id,
                        "report_path": existing.report_path,
                        "previous_report_path": None,
                    }

            raise

        finally:
            db.close()

    def get_reports(self, user_id):
        db = SessionLocal()

        try:
            return (
                db.query(EmailReport)
                .filter(
                    EmailReport.user_id == user_id
                )
                .all()
            )

        finally:
            db.close()

    def get_report(self, report_id, user_id=None):
        db = SessionLocal()

        try:
            query = db.query(EmailReport).filter(
                EmailReport.id == report_id
            )

            if user_id is not None:
                query = query.filter(
                    EmailReport.user_id == user_id
                )

            return query.first()

        finally:
            db.close()

    def delete_report(self, report_id, user_id=None):
        db = SessionLocal()

        try:
            query = db.query(EmailReport).filter(
                EmailReport.id == report_id
            )

            if user_id is not None:
                query = query.filter(
                    EmailReport.user_id == user_id
                )

            report = query.first()

            if report is None:
                return False

            db.delete(report)
            db.commit()

            return True

        finally:
            db.close()

    # ============================================================
    # USERS
    # ============================================================

    def create_user(self, username, email, hashed_password):
        db = SessionLocal()

        try:
            user = User(
                username=username,
                email=email,
                hashed_password=hashed_password,
            )

            db.add(user)
            db.commit()
            db.refresh(user)

            return user

        finally:
            db.close()

    def get_user_by_username(self, username):
        db = SessionLocal()

        try:
            return (
                db.query(User)
                .filter(
                    User.username == username
                )
                .first()
            )

        finally:
            db.close()

    def get_user_by_email(self, email):
        db = SessionLocal()

        try:
            return (
                db.query(User)
                .filter(
                    User.email == email
                )
                .first()
            )

        finally:
            db.close()

    def get_user_by_id(self, user_id):
        db = SessionLocal()

        try:
            return (
                db.query(User)
                .filter(
                    User.id == user_id
                )
                .first()
            )

        finally:
            db.close()

    def get_user_by_login(self, login):
        db = SessionLocal()

        try:
            return (
                db.query(User)
                .filter(
                    (User.username == login)
                    | (User.email == login)
                )
                .first()
            )

        finally:
            db.close()

    # ============================================================
    # CONNECTED EMAIL ACCOUNTS
    # ============================================================

    def _decrypt_email_account(self, db, account):
        """
        Decrypt Gmail tokens for application use.

        Existing plaintext tokens are automatically migrated
        to encrypted values in the database.
        """

        if account is None:
            return None

        stored_access_token = account.access_token
        stored_refresh_token = account.refresh_token

        # Decrypt tokens for application use.
        access_token = decrypt_token(stored_access_token)
        refresh_token = decrypt_token(stored_refresh_token)

        # Detect old plaintext database values.
        access_needs_migration = (
            bool(stored_access_token)
            and not stored_access_token.startswith(ENCRYPTED_PREFIX)
        )

        refresh_needs_migration = (
            bool(stored_refresh_token)
            and not stored_refresh_token.startswith(ENCRYPTED_PREFIX)
        )

        # Migrate existing plaintext tokens.
        if access_needs_migration or refresh_needs_migration:

            encrypted_access = (
                encrypt_token(stored_access_token)
                if access_needs_migration
                else stored_access_token
            )

            encrypted_refresh = (
                encrypt_token(stored_refresh_token)
                if refresh_needs_migration
                else stored_refresh_token
            )

            db.execute(
                update(EmailAccount)
                .where(
                    EmailAccount.id == account.id
                )
                .values(
                    access_token=encrypted_access,
                    refresh_token=encrypted_refresh,
                )
            )

            db.commit()
            db.refresh(account)

        # Expose decrypted tokens to application code only.
        account.access_token = access_token
        account.refresh_token = refresh_token

        return account

    def create_email_account(
        self,
        user_id,
        provider,
        email_address,
        access_token,
        refresh_token=None,
        token_expires_at=None,
    ):
        db = SessionLocal()

        try:
            account = (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.user_id == user_id,
                    EmailAccount.provider == provider,
                    EmailAccount.email_address == email_address,
                )
                .order_by(
                    EmailAccount.id.desc()
                )
                .first()
            )

            # Encrypt tokens before database storage.
            encrypted_access_token = encrypt_token(access_token)
            encrypted_refresh_token = encrypt_token(refresh_token)

            if account:

                account.access_token = encrypted_access_token

                if refresh_token:
                    account.refresh_token = encrypted_refresh_token

                account.token_expires_at = token_expires_at

                db.commit()
                db.refresh(account)

                return self._decrypt_email_account(
                    db,
                    account,
                )

            account = EmailAccount(
                user_id=user_id,
                provider=provider,
                email_address=email_address,
                access_token=encrypted_access_token,
                refresh_token=encrypted_refresh_token,
                token_expires_at=token_expires_at,
            )

            db.add(account)
            db.commit()
            db.refresh(account)

            return self._decrypt_email_account(
                db,
                account,
            )

        finally:
            db.close()

    def get_email_accounts(self, user_id):
        db = SessionLocal()

        try:
            accounts = (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.user_id == user_id
                )
                .all()
            )

            return [
                self._decrypt_email_account(db, account)
                for account in accounts
            ]

        finally:
            db.close()

    def get_email_account(self, account_id, user_id):
        db = SessionLocal()

        try:
            account = (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.id == account_id,
                    EmailAccount.user_id == user_id,
                )
                .first()
            )

            return self._decrypt_email_account(
                db,
                account,
            )

        finally:
            db.close()

    def delete_email_account(self, account_id, user_id):
        db = SessionLocal()

        try:
            account = (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.id == account_id,
                    EmailAccount.user_id == user_id,
                )
                .first()
            )

            if account is None:
                return False

            db.delete(account)
            db.commit()

            return True

        finally:
            db.close()
