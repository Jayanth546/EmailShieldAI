import json
import logging
import uuid
from pathlib import Path

from app.analyzers.attachment_analyzer import AttachmentAnalyzer
from app.analyzers.authentication_analyzer import AuthenticationAnalyzer
from app.analyzers.body_analyzer import BodyAnalyzer
from app.analyzers.header_analyzer import HeaderAnalyzer
from app.analyzers.url_analyzer import URLAnalyzer
from app.config import REPORTS_DIR
from app.database.db_service import DatabaseService
from app.services.risk_engine import RiskEngine
from app.utils.pdf_generator import PDFGenerator
from ml.prediction.spam_predictor import SpamPredictor


logger = logging.getLogger(__name__)


class EmailAnalysisService:

    def __init__(self):
        self.header = HeaderAnalyzer()
        self.url = URLAnalyzer()
        self.body = BodyAnalyzer()
        self.attachment = AttachmentAnalyzer()
        self.authentication = AuthenticationAnalyzer()

        self.risk = RiskEngine()
        self.pdf = PDFGenerator()
        self.db = DatabaseService()
        self.spam_predictor = SpamPredictor()

    @staticmethod
    def _remove_pdf_if_safe(path):
        """
        Remove an unused PDF only if it is directly inside REPORTS_DIR.
        Never delete files outside the configured reports directory.
        """

        if not path:
            return

        try:
            reports_root = Path(REPORTS_DIR).resolve()
            candidate = Path(path).resolve()

            if candidate.parent != reports_root:
                logger.warning(
                    "Skipped PDF cleanup outside reports directory: %s",
                    path,
                )
                return

            if candidate.suffix.lower() != ".pdf":
                logger.warning(
                    "Skipped cleanup of non-PDF file: %s",
                    path,
                )
                return

            candidate.unlink(missing_ok=True)

            logger.info(
                "Removed unused PDF: %s",
                candidate.name,
            )

        except (OSError, RuntimeError):
            logger.warning(
                "Could not remove unused PDF: %s",
                path,
                exc_info=True,
            )

    def analyze(
        self,
        email,
        user_id=None,
        gmail_message_id=None,
        gmail_account_email=None,
    ):
        # --------------------------------------------------
        # 1. CHECK FOR EXISTING GMAIL ANALYSIS
        # --------------------------------------------------

        if (
            user_id is not None
            and gmail_message_id
            and gmail_account_email
        ):
            existing = self.db.get_gmail_report(
                user_id=user_id,
                gmail_account_email=gmail_account_email,
                gmail_message_id=gmail_message_id,
                rfc_message_id=email.get("message_id"),
                sender=email.get("from", ""),
            )

            if existing and existing.get("analysis_json"):
                try:
                    cached_result = json.loads(
                        existing["analysis_json"]
                    )

                    if isinstance(cached_result, dict):
                        cached_result["report_id"] = existing["id"]

                        logger.info(
                            "Reusing cached Gmail analysis. "
                            "Message ID: %s, Report ID: %s",
                            gmail_message_id,
                            existing["id"],
                        )

                        return cached_result

                except (json.JSONDecodeError, TypeError):
                    logger.warning(
                        "Invalid cached analysis for Gmail message %s. "
                        "Reanalyzing.",
                        gmail_message_id,
                    )

        # --------------------------------------------------
        # 2. HEADER ANALYSIS
        # --------------------------------------------------

        header_result = self.header.analyze(email)

        # --------------------------------------------------
        # 3. URL ANALYSIS
        # --------------------------------------------------

        url_result = self.url.analyze(
            email.get("urls", [])
        )

        # --------------------------------------------------
        # 4. BODY ANALYSIS
        # --------------------------------------------------

        body_text = email.get("body", "")

        body_result = self.body.analyze(body_text)

        # --------------------------------------------------
        # 5. ATTACHMENT ANALYSIS
        # --------------------------------------------------

        attachment_result = self.attachment.analyze(
            email.get("attachments", [])
        )

        # --------------------------------------------------
        # 6. AUTHENTICATION ANALYSIS
        # --------------------------------------------------

        authentication_result = self.authentication.analyze(
            email
        )

        # --------------------------------------------------
        # 7. MACHINE LEARNING PREDICTION
        # --------------------------------------------------

        spam_result = self.spam_predictor.predict(body_text)

        # --------------------------------------------------
        # 8. RISK CALCULATION
        # --------------------------------------------------

        risk_result = self.risk.analyze(
            header_result,
            url_result,
            body_result,
            attachment_result,
            authentication_result,
            spam_result,
        )

        result = {
            "header": header_result,
            "url": url_result,
            "body": body_result,
            "attachment": attachment_result,
            "authentication": authentication_result,
            "spam": spam_result,
            "risk": risk_result,
            "risk_level": risk_result["verdict"].title(),
            "total_score": risk_result["total_score"],
        }

        # --------------------------------------------------
        # 9. GENERATE PDF AND SAVE REPORT
        # --------------------------------------------------

        report_filename = (
            f"email_report_{uuid.uuid4().hex}.pdf"
        )

        reports_directory = Path(REPORTS_DIR)
        reports_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        pdf_path = reports_directory / report_filename

        try:
            # Generate the new PDF.
            self.pdf.generate(
                result,
                str(pdf_path),
            )

            # Save the report for authenticated users.
            if user_id is not None:

                saved_report = self.db.save_report(
                    user_id,
                    email,
                    result,
                    str(pdf_path),
                    gmail_message_id=gmail_message_id,
                    gmail_account_email=gmail_account_email,
                    analysis_json=json.dumps(
                        result,
                        ensure_ascii=False,
                    ),
                )

                # Support the updated DatabaseService dictionary
                # and the previous integer-returning implementation.
                if isinstance(saved_report, dict):

                    report_id = saved_report["id"]
                    saved_path = saved_report.get("report_path")
                    previous_path = saved_report.get(
                        "previous_report_path"
                    )

                    # Another request may have saved the report first.
                    if (
                        saved_path
                        and Path(saved_path).resolve()
                        != pdf_path.resolve()
                    ):
                        self._remove_pdf_if_safe(pdf_path)

                    # Remove the old PDF only after the new
                    # report has been committed successfully.
                    if (
                        previous_path
                        and previous_path != saved_path
                    ):
                        self._remove_pdf_if_safe(previous_path)

                else:
                    # Backward compatibility with a database
                    # service that returns only the report ID.
                    report_id = saved_report

                result["report_id"] = report_id

                logger.info(
                    "Email analysis saved. "
                    "Report ID: %s, Risk: %s, Score: %s",
                    report_id,
                    result["risk_level"],
                    result["total_score"],
                )

            return result

        except Exception:
            # Remove a newly generated PDF if the database
            # operation or another subsequent step fails.
            self._remove_pdf_if_safe(pdf_path)

            logger.exception(
                "Email analysis or report saving failed. "
                "Gmail message ID: %s",
                gmail_message_id,
            )

            raise
