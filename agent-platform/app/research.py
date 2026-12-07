"""Bounded, allowlisted external source retrieval for research workflows."""
import hashlib
import ipaddress
import os
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = max(1024, min(int(os.getenv("RESEARCH_MAX_BYTES", "200000")), 1000000))
TIMEOUT = max(2.0, min(float(os.getenv("RESEARCH_TIMEOUT_SECONDS", "12")), 30.0))
MAX_REDIRECTS = 3


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.title_parts = []
        self.in_title = False
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.skip_depth:
            return
        value = " ".join(data.split())
        if value:
            self.parts.append(value)
            if self.in_title:
                self.title_parts.append(value)


def _allowed_hosts():
    return {x.strip().lower().rstrip(".") for x in os.getenv("RESEARCH_ALLOWED_HOSTS", "").split(",") if x.strip()}


def _validate_url(url):
    if not isinstance(url, str) or any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise ValueError('Research source URL contains invalid characters')
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Research sources must use credential-free HTTPS URLs")
    if parsed.port not in (None, 443):
        raise ValueError("Research source uses a disallowed port")
    host = parsed.hostname.lower().rstrip(".")
    if host not in _allowed_hosts():
        raise ValueError("Research source host is not in RESEARCH_ALLOWED_HOSTS")
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
        except OSError as exc:
            raise ValueError("Research source hostname could not be resolved") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError("Research source resolves to a non-public network address")
    return host


def _read_bounded(response):
    chunks, total = [], 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > MAX_BYTES:
            raise ValueError("Research source exceeds configured response-size limit")
        chunks.append(chunk)
    return b"".join(chunks)


def fetch_research_source(url):
    """Fetch one allowlisted HTTPS page; redirects are revalidated and bounded."""
    current = url
    with httpx.Client(timeout=TIMEOUT, trust_env=False, follow_redirects=False,
                      headers={"User-Agent": "LocalResearchAgent/1.0", "Accept": "text/html,text/plain"}) as client:
        for redirect_count in range(MAX_REDIRECTS + 1):
            _validate_url(current)
            with client.stream("GET", current) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    if redirect_count == MAX_REDIRECTS:
                        raise ValueError("Research source exceeded redirect limit")
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError("Research source returned an invalid redirect")
                    current = urljoin(current, location)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type not in {"text/html", "text/plain"}:
                    raise ValueError("Research source content type is not supported")
                raw = _read_bounded(response)
                charset = response.encoding or "utf-8"
                text = raw.decode(charset, errors="replace")
                break
        else:
            raise ValueError("Research source could not be retrieved")
    if content_type == "text/html":
        parser = _TextExtractor()
        parser.feed(text)
        title = " ".join(parser.title_parts)[:300] or current
        content = " ".join(parser.parts)
    else:
        title, content = current, text
    content = content[:MAX_BYTES]
    if not content.strip():
        raise ValueError("Research source contains no readable text")
    return {
        "url": current,
        "title": title,
        "content": content,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "trust": "untrusted_source_content",
    }


def validate_report_citations(report, fetched_sources):
    """Remove unverified Markdown links and append a deterministic verified source list."""
    import re

    verified = {item.get("url"): item for item in fetched_sources if item.get("url")}
    invalid = []

    def replace_link(match):
        label, target = match.group(1), match.group(2).strip()
        if target in verified:
            return match.group(0)
        invalid.append(target[:300])
        return label

    cleaned = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)", replace_link, report)
    section = ["", "", "## Retrieved sources"]
    if verified:
        for url, item in verified.items():
            title = str(item.get("title") or url)
            for char, entity in [("&", "&amp;"), ("[", "&#91;"), ("]", "&#93;"), ("(", "&#40;"), (")", "&#41;"), ("<", "&lt;"), (">", "&gt;"), ("`", "&#96;"), ("#", "&#35;")]:
                title = title.replace(char, entity)
            title = " ".join(title.split())[:300]
            safe_url = url.replace("(", "%28").replace(")", "%29")
            digest = str(item.get("sha256", "unavailable")).replace("`", "")
            section.append(f"- [{title}]({safe_url}) — SHA-256: `{digest}`")
            section.append(f"- [{title}]({url}) — SHA-256: `{item.get('sha256', 'unavailable')}`")
    else:
        section.append("No external sources were successfully retrieved.")
    section.extend(["", "## Citation validation", "Only Markdown links whose exact URL was fetched during this run are retained as verified citations."])
    if invalid:
        section.append(f"Removed {len(invalid)} unverified citation link(s); their claims require manual sourcing.")
    elif not verified:
        section.append("No source-backed citation could be verified.")
    else:
        section.append(f"Verified {len(verified)} retrieved source URL(s). This validates source retrieval, not whether every factual claim is entailed by its cited page.")
    return cleaned.rstrip() + "\n" + "\n".join(section) + "\n"
