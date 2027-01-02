import os

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker


DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///emailshield.db",
).strip()


def create_database_engine(database_url: str):
    """Create an engine with backend-specific connection options."""

    parsed_url = make_url(database_url)

    connect_args = {}

    if parsed_url.get_backend_name() == "sqlite":
        connect_args["check_same_thread"] = False

    return create_engine(
        database_url,
        connect_args=connect_args,
    )


engine = create_database_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def migrate_sqlite_email_reports():
    """
    Add Gmail report fields to existing SQLite databases.

    Safe to run repeatedly. Existing report data is preserved.
    """

    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:

        inspector = inspect(connection)

        if "email_reports" not in inspector.get_table_names():
            return

        existing_columns = {
            column["name"]
            for column in inspector.get_columns("email_reports")
        }

        required_columns = {
            "gmail_message_id": "VARCHAR(255)",
            "gmail_account_email": "VARCHAR(320)",
            "analysis_json": "TEXT",
        }

        for column_name, column_type in required_columns.items():

            if column_name not in existing_columns:

                connection.exec_driver_sql(
                    f"""
                    ALTER TABLE email_reports
                    ADD COLUMN {column_name} {column_type}
                    """
                )

        # Enforce one report per user, Gmail account and Gmail message.
        connection.exec_driver_sql(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            uq_email_reports_gmail_identity
            ON email_reports (
                user_id,
                gmail_account_email,
                gmail_message_id
            )
            WHERE gmail_account_email IS NOT NULL
              AND gmail_message_id IS NOT NULL
            """
        )


def init_db():
    """Create tables and apply required schema migrations."""

    # Register all models.
    from app.models import email_account, email_report, user  # noqa: F401

    # Create missing tables.
    Base.metadata.create_all(bind=engine)

    # Upgrade existing SQLite databases.
    migrate_sqlite_email_reports()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
