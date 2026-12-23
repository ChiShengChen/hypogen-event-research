"""Bounded, unverified inputs. Only V20 public text can opt in to a downstream lookup."""

import base64
import binascii
from datetime import datetime, timezone
from http.client import HTTPSConnection
from io import BytesIO
from ipaddress import IPv4Address
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
from typing import Annotated
from urllib.parse import quote, urlsplit

from pydantic import AwareDatetime, Field, model_validator

from .schema import Event, MemoryMode, Schema

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT = 60_000
MAX_PAGES = 100
MAX_BASE64 = 4 * ((MAX_BYTES + 2) // 3)
HOSTS = frozenset("""
    www.sec.gov sec.gov www.ftc.gov investor.costco.com www.asml.com investor.asml.com
    investor.nvidia.com investors.duolingo.com newsroom.spotify.com pressroom.toyota.com
    www.novonordisk.com www.deere.com newsroom.fedex.com corporate.bestbuy.com
    www.illumina.com www.roku.com www.lego.com www.globenewswire.com www.prnewswire.com
""".split())


# A US ticker, or a Taiwanese code such as 2330, 2330.TW or 8069.TWO.
Ticker = Annotated[str, Field(pattern=r"^(?:[A-Za-z]{1,5}(?:[.\-][A-Za-z])?|[0-9]{4}(?:[.\-][Tt][Ww][Oo]?)?)$")]
PublicDomain = Annotated[
    str, Field(pattern=r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$", max_length=253)
]


class AutoInput(Schema):
    world_memory: MemoryMode = "off"
    baseline_event_at: AwareDatetime | None = None
    industry: bool = Field(default=False, strict=True)
    economic_selection: bool = Field(default=False, strict=True)
    v21_enrichment: bool = Field(default=False, strict=True)
    text: str | None = Field(default=None, min_length=1, max_length=MAX_TEXT)
    url: str | None = Field(default=None, min_length=1, max_length=2048)
    pdf_base64: str | None = Field(default=None, min_length=1, max_length=MAX_BASE64)
    filename: str | None = Field(default=None, min_length=1, max_length=255)
    as_of: AwareDatetime | None = None
    max_questions: int = Field(default=6, ge=1, le=6, strict=True)
    public_domains: list[PublicDomain] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def check_input(self):
        if sum(v is not None for v in (self.text, self.url, self.pdf_base64)) != 1:
            raise ValueError("請選擇一種來源，貼上文字、公告網址或上傳 PDF。")
        if self.public_domains and (not self.text or self.as_of is not None):
            raise ValueError("公開補查只適用於未指定歷史日期的公開事件文字。")
        if self.filename and not self.pdf_base64:
            raise ValueError("檔名只適用於 PDF。")
        if self.url and self.as_of is not None:
            raise ValueError("即時讀取網址以實際取得時間為準。歷史回放請提供當時的文字或 PDF。")
        return self


class DeepInput(AutoInput):
    """A long brief may also name the issuer, so its latest SEC report or its Taiwanese open data can be read."""

    ticker: Ticker | None = None
    # Search again for the draft's own gaps and rewrite, up to nine more model calls. Left out, it follows ``public_domains``.
    refine: bool | None = Field(default=None, strict=True)

    @model_validator(mode="after")
    def refine_is_public(self):
        if self.refine and not self.public_domains:
            raise ValueError("補查重寫需要指定可查的公開網域。")
        if self.refine is None:
            self.refine = bool(self.public_domains)
        return self


def _location(url):
    """Accept only explicitly listed DNS names, a standard HTTPS port and an origin-form path."""
    if re.search(r"[\s\\\x00-\x1f\x7f]", url):
        raise ValueError("公告網址不可含空白、控制字元或反斜線。")
    parts = urlsplit(url)
    host = parts.hostname
    extra = {s.strip().lower() for s in os.getenv("RESEARCH_INTAKE_HOSTS", "").split(",")}
    if (
        parts.scheme != "https"
        or not host
        or host not in HOSTS | extra
        or not re.fullmatch(r"[a-zA-Z0-9.-]+(:443)?", parts.netloc)
        or parts.path.startswith("//")
    ):
        raise ValueError("請提供允許來源的 HTTPS 公告網址，或直接貼上原文。")
    path = quote(parts.path or "/", safe="/%:@-._~!$&'()*+,;=")
    if parts.query:
        path += "?" + quote(parts.query, safe="/%?:@-._~!$&'()*+,;=")
    return host, path


def _download(url):
    """One direct request. Resolve once, connect to a validated numeric IP, verify TLS by host."""
    host, target = _location(url)
    records = socket.getaddrinfo(host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
    addresses = [IPv4Address(row[4][0]) for row in records]
    if not addresses or any(not a.is_global or a.is_multicast or a.is_reserved for a in addresses):
        raise ValueError("網址無法解析至公開位置。")
    context = ssl.create_default_context()
    conn = HTTPSConnection(host, timeout=6, context=context)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(6)
            sock.connect((str(addresses[0]), 443))
            conn.sock = context.wrap_socket(sock, server_hostname=host)
            conn.request(
                "GET",
                target,
                headers={
                    "User-Agent": os.getenv("RESEARCH_INTAKE_USER_AGENT", "Hypogen/18"),
                    "Accept-Encoding": "identity",
                    "Accept": "text/html,application/xhtml+xml,text/plain,application/pdf",
                },
            )
            with conn.getresponse() as result:
                if (
                    result.status != 200
                    or result.getheader("Content-Encoding", "identity").lower() != "identity"
                ):
                    raise ValueError("只接受直接成功回應，不跟隨重新導向。")
                length = result.length
                if length is not None and length > MAX_BYTES:
                    raise ValueError("文件超過上限。")
                content = result.read(MAX_BYTES + 1)
                if len(content) > MAX_BYTES or (length is not None and length != len(content)):
                    raise ValueError("文件超過上限或擷取不完整。")
                return result.headers.get_content_type(), result.headers.get_content_charset(), content
    finally:
        conn.close()


def _pdf(data):
    from pypdf import PdfReader

    if not data.startswith(b"%PDF-"):
        raise ValueError("PDF 格式錯誤。")
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted:
        raise ValueError("PDF 已加密。")
    lines = []
    count = 0
    skipped = []
    truncated = False
    for page_number, page in enumerate(reader.pages, 1):
        if page_number > MAX_PAGES or count >= MAX_TEXT:
            truncated = True
            break
        text = page.extract_text().strip()
        if not text:
            skipped.append(str(page_number))
            continue
        lines.append(f"【第 {page_number} 頁】\n{text}")
        count += len(lines[-1])
    if not lines:
        raise ValueError("PDF 沒有可讀文字。")
    notes = []
    if skipped:
        notes.append(f"【第 {','.join(skipped)} 頁未擷取到文字】")
    if truncated:
        notes.append("【僅擷取 PDF 前段】")
    return "\n".join(notes + lines)


def _extract(mode, data):
    if mode == "pdf":
        return _pdf(data)
    mime, charset, content = _download(data.decode("utf-8"))
    if mime == "application/pdf":
        return _pdf(content)
    if mime not in {"text/html", "application/xhtml+xml", "text/plain"}:
        raise ValueError("不支援的文件類型。")
    if charset and charset not in {"utf-8", "us-ascii", "windows-1252", "iso-8859-1", "big5"}:
        raise ValueError("不支援的文字編碼。")
    text = content.decode(charset or "utf-8-sig")
    if mime == "text/plain":
        return text
    from .full_revision import parse_filing

    return "\n".join(row["text"] for row in parse_filing(text, document_id="intake"))


def _excerpt(text):
    """Clip lengthy filings at a line or sentence boundary, never part way through a number."""
    value = text.strip()
    if len(value) <= MAX_TEXT:
        return value
    notice = "【僅擷取前段，後文未分析】\n"
    prefix = value[: MAX_TEXT - len(notice)]
    end = max((m.end() for m in re.finditer(r"\n|[。！？]|[.!?](?=\s)", prefix)), default=0)
    if not end:
        raise ValueError("文件缺少可安全截取的段落。")
    return notice + prefix[:end].rstrip()


def _bounded(mode, data):
    # Bound the full DNS/TLS/request/parser lifetime, even for a slow stream or a malformed PDF.
    try:
        process = subprocess.run(
            [sys.executable, "-m", "research_app.auto_intake", mode],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=Path(__file__).resolve().parent.parent,
            timeout=15,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("讀取文件逾時。請改貼公告文字或重點頁面。") from exc
    if process.returncode != 0:
        if mode == "pdf":
            raise ValueError("無法讀取 PDF。請提供未加密的文字版，掃描檔須先轉成文字。")
        raise ValueError("公告無法讀取。請確認來源允許擷取，或貼上原文。")
    return process.stdout.decode("utf-8")


def to_event(payload: AutoInput) -> Event:
    if payload.url:
        _location(payload.url)
        body = _bounded("url", payload.url.encode("utf-8"))
        cutoff = datetime.now(timezone.utc)
        label = f"公告網址，內容待核對。取得時間 {cutoff.isoformat()}\n{payload.url}"
    elif payload.pdf_base64:
        try:
            data = base64.b64decode(payload.pdf_base64, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("請傳有效的 PDF base64 資料。") from exc
        if len(data) > MAX_BYTES or not data.startswith(b"%PDF-"):
            raise ValueError("請傳 5 MiB 以內的 PDF。")
        body = _bounded("pdf", data)
        cutoff = payload.as_of or datetime.now(timezone.utc)
        filename = re.split(r"[/\\]", payload.filename or "")[-1]
        label = "上傳 PDF，文字擷取結果待核對。" + " ".join(filename.split())
    else:
        label = "使用者貼上文字，來源待核對。"
        body = payload.text
        cutoff = payload.as_of or datetime.now(timezone.utc)
    if not body or not body.strip() or "\x00" in body:
        raise ValueError("沒有可供分析的文字。")
    return Event(
        event_text=f"【{label}】\n{body.strip()}",
        as_of=cutoff,
        industry=payload.industry,
        world_memory=payload.world_memory,
        economic_selection=payload.economic_selection,
        v21_enrichment=payload.v21_enrichment,
        perspective_count=payload.max_questions,
        search_mode="live" if payload.public_domains else "off",
        search_domains=payload.public_domains,
    )


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        limit = 512 * 1024 * 1024
        current, hard = resource.getrlimit(resource.RLIMIT_AS)
        if current == resource.RLIM_INFINITY or current > limit:
            resource.setrlimit(resource.RLIMIT_AS, (limit, hard))
    value = _extract(sys.argv[1], sys.stdin.buffer.read(MAX_BYTES + 1))
    sys.stdout.buffer.write(_excerpt(value).encode("utf-8"))
