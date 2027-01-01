import logging
import os
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.auth.dependencies import get_current_user
from app.config import REPORTS_DIR
from app.database.db_service import DatabaseService

router = APIRouter()

db = DatabaseService()

logger = logging.getLogger(__name__)

# ============================================================
# REPORT FILE SECURITY
# ============================================================

def _resolve_report_pdf_path(stored_path: str) -> Path:
    """
    Validate a stored report path.

    Reject symbolic links in any path component below
    the configured reports directory.
    """

    configured_reports_dir = Path(
        os.path.abspath(REPORTS_DIR)
    )

    reports_dir = REPORTS_DIR.resolve()

    report_path = Path(stored_path)

    # Reject parent-directory traversal.
    if ".." in report_path.parts:
        raise HTTPException(
            status_code=400,
            detail="Invalid report path",
        )

    # Resolve relative paths against the application directory.
    if not report_path.is_absolute():
        report_path = Path("/app") / report_path

    # Normalize the path without resolving symbolic links.
    report_path = Path(os.path.abspath(report_path))

    # Ensure the supplied path belongs to the configured directory.
    try:
        relative_path = report_path.relative_to(
            configured_reports_dir
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid report path",
        ) from exc

    # Reject symbolic links in every component below the
    # configured reports directory.
    current_path = configured_reports_dir

    for component in relative_path.parts:
        current_path = current_path / component

        if current_path.is_symlink():
            raise HTTPException(
                status_code=400,
                detail="Invalid report file",
            )

    # Construct the corresponding path under the canonical root.
    report_path = reports_dir.joinpath(*relative_path.parts)

    # Only allow PDF files.
    if report_path.suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=400,
            detail="Invalid report file",
        )

    # Reject directories and other non-regular file targets.
    if report_path.exists() and not report_path.is_file():
        raise HTTPException(
            status_code=400,
            detail="Invalid report file",
        )

    return report_path

# ============================================================
# GET ALL REPORTS FOR CURRENT USER
# ============================================================

@router.get("/reports")
def get_reports(
    current_user=Depends(get_current_user),
):
    reports = db.get_reports(current_user.id)

    return [
        {
            "id": report.id,
            "sender": report.sender,
            "message_id": report.message_id,
            "risk_level": report.risk_level,
            "total_score": report.total_score,
            "report_path": report.report_path,
        }
        for report in reports
    ]


# ============================================================
# GET SINGLE REPORT
# ============================================================

@router.get("/reports/{report_id}")
def get_report(
    report_id: int,
    current_user=Depends(get_current_user),
):
    report = db.get_report(
        report_id,
        user_id=current_user.id,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    return {
        "id": report.id,
        "sender": report.sender,
        "message_id": report.message_id,
        "body": report.body,
        "risk_level": report.risk_level,
        "total_score": report.total_score,
        "report_path": report.report_path,
    }


# ============================================================
# DOWNLOAD REPORT PDF
# ============================================================

@router.get("/reports/{report_id}/pdf")
def download_report_pdf(
    report_id: int,
    current_user=Depends(get_current_user),
):
    report = db.get_report(
        report_id,
        user_id=current_user.id,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    report_path = _resolve_report_pdf_path(
        report.report_path
    )

    # Verify that the PDF exists.
    if not report_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="PDF report file not found",
        )

    return FileResponse(
        path=report_path,
        media_type="application/pdf",
        filename=report_path.name,
    )


# ============================================================
# DELETE REPORT
# ============================================================

@router.delete("/reports/{report_id}")
def delete_report(
    report_id: int,
    current_user=Depends(get_current_user),
):
    # Find report belonging to authenticated user.
    report = db.get_report(
        report_id,
        user_id=current_user.id,
    )

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    # Validate PDF path before modifying the database.
    report_path = None

    if report.report_path:
        report_path = _resolve_report_pdf_path(
            report.report_path
        )

    # Delete database record first.
    deleted = db.delete_report(
        report_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Report not found",
        )

    # Delete PDF only after successful database deletion.
    if report_path is not None:
        try:
            if report_path.is_file():
                report_path.unlink()

        except OSError as exc:
            logger.exception(
                "Report record %s was deleted, "
                "but PDF cleanup failed",
                report_id,
            )

            raise HTTPException(
                status_code=500,
                detail=(
                    "Report record was deleted, "
                    "but PDF cleanup failed"
                ),
            ) from exc

    return {
        "message": "Report deleted successfully",
        "report_id": report_id,
    }
