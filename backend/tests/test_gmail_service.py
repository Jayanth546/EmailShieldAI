from app.services.gmail_service import (
    EmailHTMLExtractor,
    GmailService,
)


def make_url(length):
    prefix = "https://example.com/"
    return prefix + ("a" * (length - len(prefix)))


def test_extract_normal_url():
    service = GmailService()

    result = service._extract_urls(
        "Visit https://example.com/security"
    )

    assert result == ["https://example.com/security"]


def test_extract_urls_removes_duplicates():
    service = GmailService()

    result = service._extract_urls(
        "https://example.com https://example.com"
    )

    assert result == ["https://example.com"]


def test_extract_url_at_maximum_length():
    service = GmailService()
    url = make_url(2048)

    result = service._extract_urls(url)

    assert result == [url]
    assert len(result[0]) == 2048


def test_extract_url_over_maximum_length():
    service = GmailService()
    url = make_url(2049)

    result = service._extract_urls(url)

    assert result == []


def test_html_extractor_accepts_normal_url():
    extractor = EmailHTMLExtractor()

    extractor.feed(
        '<a href="https://example.com/security">Open</a>'
    )

    assert extractor.urls == [
        "https://example.com/security"
    ]


def test_html_extractor_rejects_oversized_url():
    extractor = EmailHTMLExtractor()
    url = make_url(2049)

    extractor.feed(
        f'<a href="{url}">Open</a>'
    )

    assert extractor.urls == []
