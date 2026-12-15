"""Intake tests use inert local bytes and mocked HTTPS transport only."""

import base64
from datetime import datetime, timezone
from email.message import Message
from io import BytesIO
from subprocess import TimeoutExpired
from unittest.mock import MagicMock

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest

from research_app import auto_intake as intake
from research_app.auto_intake import AutoInput, to_event

EXAMPLE = "https://www.sec.gov/Archives/sample.htm"


def pdf_bytes(*, empty=False, encrypted=False):
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=150)
    if not empty:
        page = writer.add_blank_page(width=400, height=150)
        font = DictionaryObject(
            {
                NameObject(k): NameObject(v)
                for k, v in (("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica"))
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 30 100 Td (Gross margin 20%) Tj ET")
        page[NameObject("/Contents")] = stream
    if encrypted:
        writer.encrypt("example")
    out = BytesIO()
    writer.write(out)
    return out.getvalue()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"text": " "},
        {"text": "announcement", "url": EXAMPLE},
        {"text": "announcement", "filename": "sample.pdf"},
        {"text": "x", "max_questions": 0},
        {"text": "x", "max_questions": True},
        {"text": "x", "max_questions": 7},
        {"text": "x" * (intake.MAX_TEXT + 1)},
        {"text": "x", "as_of": "2024-12-01T00:00:00"},
        {"url": EXAMPLE, "as_of": "2024-12-01T00:00:00Z"},
    ],
)
def test_invalid_input(payload):
    with pytest.raises(ValueError):
        AutoInput(**payload)


def test_unverified_text_is_not_a_disclosure():
    event = to_event(AutoInput(text="公告內容", as_of="2025-02-03T00:00:00+08:00", max_questions=3))
    assert event.event_text.endswith("公告內容") and "待核對" in event.event_text
    assert not event.documents and event.search_mode == "off"
    assert event.perspective_count == 3 and event.as_of.hour == 0


def test_pdf_in_subprocess_preserves_page_order_and_records_blank_page():
    payload = AutoInput(
        pdf_base64=base64.b64encode(pdf_bytes()).decode(), filename="/home/local/report.pdf"
    )
    event = to_event(payload)
    assert "report.pdf" in event.event_text and "/home" not in event.event_text
    assert "第 1 頁未擷取到文字" in event.event_text
    assert "【第 2 頁】\nGross margin 20%" in event.event_text
    assert event.perspective_count == 6 and not event.documents


@pytest.mark.parametrize(
    "encoded",
    [
        "invalid*",
        "YWJj",
        base64.b64encode(b"%PDF-invalid").decode(),
        base64.b64encode(pdf_bytes(empty=True)).decode(),
        base64.b64encode(pdf_bytes(encrypted=True)).decode(),
    ],
)
def test_pdf_failure(encoded):
    with pytest.raises(ValueError, match="PDF"):
        to_event(AutoInput(pdf_base64=encoded))


@pytest.mark.parametrize(
    "url",
    [
        "http://www.sec.gov/file.htm",
        "https://other.example/path",
        "https://www.sec.gov.external.example",
        "https://www.sec.gov:8443/",
        "https://user@www.sec.gov/file",
        "https://www.sec.gov//any",
        "https://www.sec.gov\\x",
        "https://127.0.0.1/file",
        "file:///tmp/a",
    ],
)
def test_url_rejected_before_transport(monkeypatch, url):
    monkeypatch.setattr(intake, "_bounded", lambda *_: pytest.fail("worker should not start"))
    monkeypatch.delenv("RESEARCH_INTAKE_HOSTS", raising=False)
    with pytest.raises(ValueError):
        to_event(AutoInput(url=url))


def test_explicit_host_and_utc_observation_time(monkeypatch):
    monkeypatch.setenv("RESEARCH_INTAKE_HOSTS", "corp.example, news.example")
    monkeypatch.setattr(intake, "_bounded", lambda mode, data: "公告內文")
    url = "https://corp.example:443/a?lang=zh#page=2"
    assert intake._location(url) == ("corp.example", "/a?lang=zh")
    with pytest.raises(ValueError):
        intake._location("https://sub.corp.example/")
    before = datetime.now(timezone.utc)
    event = to_event(AutoInput(url=url))
    assert before <= event.as_of <= datetime.now(timezone.utc)
    assert url in event.event_text and event.as_of.isoformat() in event.event_text
    assert "公告內文" in event.event_text and not event.documents


def test_host_resolving_to_private_address_is_rejected(monkeypatch):
    monkeypatch.setattr(
        intake.socket,
        "getaddrinfo",
        lambda *a, **kw: [(None, None, None, None, (v, 443)) for v in ("1.1.1.1", "10.0.0.1")],
    )
    monkeypatch.setattr(intake.socket, "socket", lambda *_: pytest.fail("no socket expected"))
    with pytest.raises(ValueError):
        intake._download(EXAMPLE)


def test_one_https_request_and_bounded_body(monkeypatch):
    fake_socket, connection, context, resolver = MagicMock(), MagicMock(), MagicMock(), MagicMock()
    resolver.return_value = [(None, None, None, None, ("1.1.1.1", 443))]
    monkeypatch.setattr(intake.socket, "getaddrinfo", resolver)
    monkeypatch.setattr(intake.socket, "socket", lambda *_: fake_socket)
    monkeypatch.setattr(intake, "HTTPSConnection", lambda *a, **kw: connection)
    monkeypatch.setattr(intake.ssl, "create_default_context", lambda: context)
    response = connection.getresponse.return_value.__enter__.return_value
    response.status = 200
    response.length = None
    response.getheader.return_value = "identity"
    response.headers = Message()
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    response.read.return_value = b"<script>ignored</script><p>Revenue</p><div hidden>omit</div>"
    assert intake._extract("url", EXAMPLE.encode()) == "Revenue"
    resolver.assert_called_once()
    raw = fake_socket.__enter__.return_value
    raw.connect.assert_called_once_with(("1.1.1.1", 443))
    context.wrap_socket.assert_called_once_with(raw, server_hostname="www.sec.gov")
    assert connection.request.call_args.args == ("GET", "/Archives/sample.htm")
    response.read.assert_called_once_with(intake.MAX_BYTES + 1)
    connection.close.assert_called_once()
    response.status = 301
    with pytest.raises(ValueError):
        intake._download(EXAMPLE)
    assert connection.request.call_count == 2
    response.status = 200
    response.length = 90
    with pytest.raises(ValueError, match="不完整"):
        intake._download(EXAMPLE)
    response.length = None
    response.read.return_value = b"x" * (intake.MAX_BYTES + 1)
    with pytest.raises(ValueError):
        intake._download(EXAMPLE)


def test_worker_timeout(monkeypatch):
    def timeout(*args, **kwargs):
        raise TimeoutExpired("intake", kwargs["timeout"])

    monkeypatch.setattr(intake.subprocess, "run", timeout)
    with pytest.raises(ValueError, match="逾時"):
        to_event(AutoInput(url=EXAMPLE))


def test_excerpt_does_not_truncate_financial_numbers(monkeypatch):
    monkeypatch.setattr(intake, "MAX_TEXT", 35)
    text = "首季營收提高。第二季淨利由原來的1,200.55元提高到新的1,230.65元。"
    result = intake._excerpt(text)
    assert "後文未分析" in result and result.endswith("首季營收提高。")
    with pytest.raises(ValueError):
        intake._excerpt("1" * 50)


def test_downloaded_pdf_uses_the_same_text_extractor(monkeypatch):
    monkeypatch.setattr(intake, "_download", lambda url: ("application/pdf", None, pdf_bytes()))
    assert "Gross margin 20%" in intake._extract("url", EXAMPLE.encode())
    monkeypatch.setattr(intake, "_download", lambda url: ("image/png", None, b"not a report"))
    with pytest.raises(ValueError):
        intake._extract("url", EXAMPLE.encode())
