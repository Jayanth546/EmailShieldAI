from sqlalchemy import (
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text,
)
from sqlalchemy.orm import relationship

from app.database.database import Base


class EmailReport(Base):
    __tablename__ = "email_reports"

    __table_args__ = (
        Index(
            "uq_email_reports_gmail_identity",
            "user_id",
            "gmail_account_email",
            "gmail_message_id",
            unique=True,
            sqlite_where=text(
                "gmail_account_email IS NOT NULL "
                "AND gmail_message_id IS NOT NULL"
            ),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )

    risk_level = Column(String(20))
    total_score = Column(Integer)

    sender = Column(String(255))
    message_id = Column(String(255))

    gmail_message_id = Column(String(255), nullable=True)
    gmail_account_email = Column(String(320), nullable=True)

    analysis_json = Column(Text, nullable=True)

    report_path = Column(String(255))
    body = Column(Text)

    user = relationship(
        "User",
        back_populates="reports",
    )
