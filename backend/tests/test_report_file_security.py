import pytest
from fastapi import HTTPException

from app.api import report_routes


def test_valid_pdf_path_inside_reports_directory(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    pdf_path = reports_dir / "report.pdf"
    pdf_path.write_bytes(b"%PDF-test")

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    result = report_routes._resolve_report_pdf_path(
        str(pdf_path)
    )

    assert result == pdf_path.resolve()


def test_report_path_outside_reports_directory_rejected(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    outside_pdf = tmp_path / "outside.pdf"
    outside_pdf.write_bytes(b"%PDF-test")

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes._resolve_report_pdf_path(
            str(outside_pdf)
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid report path"


def test_symbolic_link_report_path_rejected(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    target_pdf = reports_dir / "target.pdf"
    target_pdf.write_bytes(b"%PDF-test")

    link_path = reports_dir / "linked.pdf"
    link_path.symlink_to(target_pdf)

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes._resolve_report_pdf_path(
            str(link_path)
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid report file"

    # The original target must remain untouched.
    assert target_pdf.is_file()


def test_non_pdf_report_path_rejected(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    text_path = reports_dir / "report.txt"
    text_path.write_text("test report")

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes._resolve_report_pdf_path(
            str(text_path)
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid report file"


def test_missing_pdf_path_can_be_resolved_for_cleanup(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    missing_pdf = reports_dir / "missing.pdf"

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    result = report_routes._resolve_report_pdf_path(
        str(missing_pdf)
    )

    assert result == missing_pdf.resolve()
    assert not result.exists()


def test_symlinked_parent_directory_rejected(
    tmp_path,
    monkeypatch,
):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()

    actual_dir = reports_dir / "actual"
    actual_dir.mkdir()

    target_pdf = actual_dir / "report.pdf"
    target_pdf.write_bytes(b"%PDF-test")

    linked_dir = reports_dir / "linked"
    linked_dir.symlink_to(
        actual_dir,
        target_is_directory=True,
    )

    linked_pdf = linked_dir / "report.pdf"

    monkeypatch.setattr(
        report_routes,
        "REPORTS_DIR",
        reports_dir,
    )

    with pytest.raises(HTTPException) as exc_info:
        report_routes._resolve_report_pdf_path(
            str(linked_pdf)
        )

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Invalid report file"

    # The actual PDF must remain untouched.
    assert target_pdf.is_file()
