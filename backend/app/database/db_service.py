from app.database.database import SessionLocal
from app.models.email_account import EmailAccount
from app.models.email_report import EmailReport
from app.models.user import User


class DatabaseService:

    # ============================================================
    # EMAIL REPORTS
    # ============================================================

    def save_report(self, user_id, email, result, report_path):
        db = SessionLocal()

        try:
            report = EmailReport(
                user_id=user_id,
                sender=email.get("from", ""),
                message_id=email.get("message_id"),
                body=email.get("body", ""),
                risk_level=result["risk_level"],
                total_score=result["total_score"],
                report_path=report_path,
            )

            db.add(report)
            db.commit()
            db.refresh(report)

            return report.id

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

    # ============================================================
    # CONNECTED EMAIL ACCOUNTS
    # ============================================================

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
                .order_by(EmailAccount.id.desc())
                .first()
            )

            if account:
                account.access_token = access_token

                if refresh_token:
                    account.refresh_token = refresh_token

                account.token_expires_at = token_expires_at

                db.commit()
                db.refresh(account)

                return account

            account = EmailAccount(
                user_id=user_id,
                provider=provider,
                email_address=email_address,
                access_token=access_token,
                refresh_token=refresh_token,
                token_expires_at=token_expires_at,
            )

            db.add(account)
            db.commit()
            db.refresh(account)

            return account

        finally:
            db.close()

    def get_email_accounts(self, user_id):
        db = SessionLocal()

        try:
            return (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.user_id == user_id
                )
                .all()
            )

        finally:
            db.close()

    def get_email_account(self, account_id, user_id):
        db = SessionLocal()

        try:
            return (
                db.query(EmailAccount)
                .filter(
                    EmailAccount.id == account_id,
                    EmailAccount.user_id == user_id,
                )
                .first()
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
