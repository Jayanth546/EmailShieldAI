
import logging

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.dependencies import get_current_user
from app.schemas.email_schema import EmailRequest
from app.services.email_analysis_service import EmailAnalysisService
from app.services.gmail_service import GmailService

logger = logging.getLogger(__name__)

router = APIRouter()

gmail_service = GmailService()
analysis_service = EmailAnalysisService()


# ============================================================
# LIST GMAIL MESSAGES
# ============================================================

@router.get("/messages")
def list_gmail_messages(
    max_results: int = Query(default=10, ge=1, le=50),
    current_user=Depends(get_current_user),
):
    try:
        messages = gmail_service.list_messages(
            current_user.id,
            max_results,
        )

        return {
            "count": len(messages),
            "messages": messages,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Failed to retrieve Gmail messages")

        raise HTTPException(
            status_code=502,
            detail="Failed to retrieve Gmail messages",
        ) from exc


# ============================================================
# GET INDIVIDUAL GMAIL MESSAGE
# ============================================================

@router.get("/messages/{message_id}")
def get_gmail_message(
    message_id: str,
    current_user=Depends(get_current_user),
):
    try:
        message = gmail_service.get_message(
            current_user.id,
            message_id,
        )

        return gmail_service.parse_message(message)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to retrieve Gmail message %s",
            message_id,
        )

        raise HTTPException(
            status_code=502,
            detail="Failed to retrieve Gmail message",
        ) from exc


# ============================================================
# ANALYZE INDIVIDUAL GMAIL MESSAGE
# ============================================================

@router.post("/analyze/{message_id}")
def analyze_gmail_message(
    message_id: str,
    current_user=Depends(get_current_user),
):
    try:
        # Retrieve full Gmail message.
        message = gmail_service.get_message(
            current_user.id,
            message_id,
        )

        # Parse Gmail message.
        parsed_email = gmail_service.parse_message(message)

        # Validate parsed email.
        validated_email = EmailRequest.model_validate(
            parsed_email
        )

        email_data = validated_email.model_dump(
            by_alias=True
        )

        # Identify connected Gmail account.
        profile = gmail_service.get_profile(current_user.id)

        gmail_account_email = profile.get("emailAddress")

        if not gmail_account_email:
            raise ValueError(
                "Unable to identify connected Gmail account"
            )

        # Perform analysis with Gmail identity.
        # Existing reports will be reused when available.
        return analysis_service.analyze(
            email_data,
            current_user.id,
            gmail_message_id=message_id,
            gmail_account_email=gmail_account_email,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to analyze Gmail message %s",
            message_id,
        )

        raise HTTPException(
            status_code=502,
            detail="Failed to analyze Gmail message",
        ) from exc


# ============================================================
# GMAIL SECURITY DASHBOARD
# ============================================================

@router.get("/dashboard")
def get_gmail_dashboard(
    max_results: int = Query(default=10, ge=1, le=50),
    current_user=Depends(get_current_user),
):
    try:
        # Identify Gmail account before processing messages.
        profile = gmail_service.get_profile(current_user.id)

        gmail_account_email = profile.get("emailAddress")

        if not gmail_account_email:
            raise ValueError(
                "Unable to identify connected Gmail account"
            )

        # Retrieve Gmail message list.
        messages = gmail_service.list_messages(
            current_user.id,
            max_results,
        )

        dashboard_messages = []
        failed_count = 0

        for message in messages:
            message_id = message.get("id")

            try:
                if not message_id:
                    raise ValueError(
                        "Gmail message ID is missing"
                    )

                # Retrieve full Gmail message.
                gmail_message = gmail_service.get_message(
                    current_user.id,
                    message_id,
                )

                # Parse Gmail message.
                parsed_email = gmail_service.parse_message(
                    gmail_message
                )

                # Validate parsed email.
                validated_email = EmailRequest.model_validate(
                    parsed_email
                )

                email_data = validated_email.model_dump(
                    by_alias=True
                )

                # Analyze or reuse existing Gmail report.
                analysis = analysis_service.analyze(
                    email_data,
                    current_user.id,
                    gmail_message_id=message_id,
                    gmail_account_email=gmail_account_email,
                )

                headers = gmail_message.get(
                    "payload", {}
                ).get("headers", [])

                dashboard_messages.append(
                    {
                        "id": message_id,
                        "thread_id": gmail_message.get(
                            "threadId"
                        ),
                        "from": parsed_email.get("from"),
                        "subject": gmail_service._get_header(
                            headers,
                            "Subject",
                        ),
                        "date": gmail_service._get_header(
                            headers,
                            "Date",
                        ),
                        "snippet": gmail_message.get(
                            "snippet", ""
                        ),
                        "risk_score": analysis["risk"][
                            "total_score"
                        ],
                        "risk_level": analysis["risk_level"],
                        "spam_classification": analysis[
                            "spam"
                        ]["label"],
                        "spam_probability": analysis[
                            "spam"
                        ].get("spam_probability"),
                        "report_id": analysis.get("report_id"),
                    }
                )

            except Exception:
                failed_count += 1

                logger.exception(
                    "Failed to process Gmail message %s",
                    message_id,
                )

                continue

        return {
            "account": {
                "provider": "gmail",
                "email": gmail_account_email,
            },
            "count": len(dashboard_messages),
            "failed_count": failed_count,
            "messages": dashboard_messages,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to generate Gmail security dashboard"
        )

        raise HTTPException(
            status_code=502,
            detail="Failed to generate Gmail security dashboard",
        ) from exc
