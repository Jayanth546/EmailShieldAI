import logging

from fastapi import APIRouter, Depends, HTTPException, Query

logger = logging.getLogger(__name__)

from app.auth.dependencies import get_current_user
from app.schemas.email_schema import EmailRequest
from app.services.email_analysis_service import EmailAnalysisService
from app.services.gmail_service import GmailService

router = APIRouter()
gmail_service = GmailService()
analysis_service = EmailAnalysisService()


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
        raise HTTPException(
            status_code=502,
            detail="Failed to retrieve Gmail messages",
        ) from exc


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
        raise HTTPException(
            status_code=502,
            detail="Failed to retrieve Gmail message",
        ) from exc


@router.post("/analyze/{message_id}")
def analyze_gmail_message(
    message_id: str,
    current_user=Depends(get_current_user),
):
    try:
        message = gmail_service.get_message(
            current_user.id,
            message_id,
        )

        parsed_email = gmail_service.parse_message(message)

        validated_email = EmailRequest.model_validate(
            parsed_email
        )

        email_data = validated_email.model_dump(
            by_alias=True
        )

        return analysis_service.analyze(
            email_data,
            current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail="Failed to analyze Gmail message",
        ) from exc

@router.get("/dashboard")
def get_gmail_dashboard(
    max_results: int = Query(default=10, ge=1, le=50),
    current_user=Depends(get_current_user),
):
    try:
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
                    raise ValueError("Gmail message ID is missing")

                # Retrieve full Gmail message
                gmail_message = gmail_service.get_message(
                    current_user.id,
                    message_id,
                )

                # Parse email
                parsed_email = gmail_service.parse_message(
                    gmail_message
                )

                # Validate parsed email
                validated_email = EmailRequest.model_validate(
                    parsed_email
                )

                email_data = validated_email.model_dump(
                    by_alias=True
                )

                # Security analysis
                analysis = analysis_service.analyze(
                    email_data,
                    current_user.id,
                )

                dashboard_messages.append(
                    {
                        "id": message_id,
                        "thread_id": gmail_message.get("threadId"),
                        "from": parsed_email.get("from"),
                        "subject": gmail_service._get_header(
                            gmail_message.get("payload", {}).get("headers", []),
                            "Subject",
                        ),
                        "date": gmail_service._get_header(
                            gmail_message.get("payload", {}).get("headers", []),
                            "Date",
                        ),
                        "snippet": gmail_message.get("snippet", ""),
                        "risk_score": analysis["risk"]["total_score"],
                        "risk_level": analysis["risk_level"],
                        "spam_classification": analysis["spam"]["label"],
                        "spam_probability": analysis["spam"].get(
                            "spam_probability"
                        ),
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

        profile = gmail_service.get_profile(current_user.id)

        return {
            "account": {
                "provider": "gmail",
                "email": profile.get("emailAddress"),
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
