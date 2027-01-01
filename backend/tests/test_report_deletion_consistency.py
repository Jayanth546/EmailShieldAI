from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api import report_routes


def configure_delete_route(monkeypatch, pdf_path):
    report = SimpleNamespace(
        report_path=str(pdf_path),
    )

    monkeypatch.setattr(
        report_routes.db,
        "get_report",
        lambda report_id, user_id: report,
    )

    monkeypatch.setattr(
        report_routes,
        "_resolve_report_pdf_path",
        lambda stored_path: pdf_path,
    )


def test_database_failure_keeps_pdf_file(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "report.pdf"
    pdf_path.write_bytes(b"%PDF-test")

    configure_delete_route(monkeypatch, pdf_path)

    def fail_database_delete(report_id, user_id):
        assert pdf_path.is_file()
        raise RuntimeError("Database deletion failed")

    monkeypatch.setattr(
        report_routes.db,
        "delete_report",
        fail_database_delete,
    )

    with pytest.raises(RuntimeError):
        report_routes.delete_report(
            report_id=1,
            current_user=SimpleNamespace(id=10),
        )

    # PDF must remain when database deletion fails.
    assert pdf_path.is_file()


def test_database_returning_false_keeps_pdf_file(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "report.pdf"
    pdf_path.write_bytes(b"%PDF-test")

    configure_delete_route(monkeypatch, pdf_path)

    monkeypatch.setattr(
        report_routes.db,
        "delete_report",
        lambda report_id, user_id: False,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes.delete_report(
            report_id=1,
            current_user=SimpleNamespace(id=10),
        )

    assert exc_info.value.status_code == 404
    assert pdf_path.is_file()


def test_successful_database_delete_removes_pdf(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "report.pdf"
    pdf_path.write_bytes(b"%PDF-test")

    configure_delete_route(monkeypatch, pdf_path)

    def successful_delete(report_id, user_id):
        assert report_id == 1
        assert user_id == 10
        assert pdf_path.is_file()
        return True

    monkeypatch.setattr(
        report_routes.db,
        "delete_report",
        successful_delete,
    )

    response = report_routes.delete_report(
        report_id=1,
        current_user=SimpleNamespace(id=10),
    )

    assert response["message"] == "Report deleted successfully"
    assert response["report_id"] == 1
    assert not pdf_path.exists()


def test_pdf_cleanup_failure_returns_500(
    tmp_path,
    monkeypatch,
):
    pdf_path = tmp_path / "report.pdf"
    pdf_path.write_bytes(b"%PDF-test")

    configure_delete_route(monkeypatch, pdf_path)

    database_deleted = []

    monkeypatch.setattr(
        report_routes.db,
        "delete_report",
        lambda report_id, user_id: database_deleted.append(
            report_id
        ) or True,
    )

    original_unlink = Path.unlink

    def fail_pdf_unlink(self, *args, **kwargs):
        if self == pdf_path:
            raise PermissionError("Permission denied")

        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(
        Path,
        "unlink",
        fail_pdf_unlink,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes.delete_report(
            report_id=1,
            current_user=SimpleNamespace(id=10),
        )

    assert exc_info.value.status_code == 500

    assert exc_info.value.detail == (
        "Report record was deleted, but PDF cleanup failed"
    )

    assert database_deleted == [1]

    # PDF remains because filesystem cleanup failed.
    assert pdf_path.is_file()
