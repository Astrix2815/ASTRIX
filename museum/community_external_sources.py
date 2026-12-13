"""Allowlisted, bounded external source research for Owner-reviewed knowledge proposals.

Only explicitly approved HTTPS hostnames are fetched. Redirects, credentials,
IP literals, non-HTML responses, oversized pages and private/local hostnames are
rejected. Retrieved text is evidence only and is never auto-promoted.
"""
from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import ipaddress
import re
import socket
from urllib.parse import urlsplit, urlunsplit

import aiohttp


MAX_BYTES = 750_000
MAX_TEXT_CHARS = 12_000
MAX_SOURCES = 5
TIMEOUT = aiohttp.ClientTimeout(total=12, connect=5, sock_read=8)


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.title_parts = []
        self.in_title = False
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.casefold()
        if tag in {"script", "style", "noscript", "svg", "form", "nav", "footer", "header"}:
            self.skip_depth += 1
        if tag == "title":
            self.in_title = True
        if tag in {"p", "br", "div", "li", "h1", "h2", "h3", "article"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.casefold()
        if tag in {"script", "style", "noscript", "svg", "form", "nav", "footer", "header"}:
            self.skip_depth = max(0, self.skip_depth - 1)
        if tag == "title":
            self.in_title = False
        if tag in {"p", "div", "li", "h1", "h2", "h3", "article"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth:
            return
        value = " ".join(str(data).split())
        if not value:
            return
        if self.in_title:
            self.title_parts.append(value)
        self.parts.append(value)


class _PublicResolver(aiohttp.abc.AbstractResolver):
    """Resolve only public IPs to reduce SSRF and DNS-rebinding exposure."""
    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        loop = asyncio.get_running_loop()
        records = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM, family=family)
        output = []
        for record_family, socktype, proto, canonname, sockaddr in records:
            address = ipaddress.ip_address(sockaddr[0])
            if not address.is_global:
                raise OSError("Source hostname resolved to a non-public IP address.")
            output.append({
                "hostname": host, "host": str(address), "port": port,
                "family": record_family, "proto": proto, "flags": 0,
            })
        if not output:
            raise OSError("Source hostname did not resolve to a public address.")
        return output

    async def close(self):
        return None


def normalize_url(value: str) -> tuple[str, str]:
    raw = str(value or "").strip().strip("<>")
    parsed = urlsplit(raw)
    if parsed.scheme.casefold() != "https" or not parsed.hostname:
        raise ValueError("Only HTTPS source URLs are allowed.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing credentials are not allowed.")
    host = parsed.hostname.casefold().rstrip(".")
    if parsed.port not in (None, 443):
        raise ValueError("Only the standard HTTPS port 443 is allowed.")
    if len(host) > 253 or "." not in host:
        raise ValueError("Use a public fully-qualified domain name.")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
        raise ValueError("Private or local IP addresses are not allowed.")
    if ip is not None:
        raise ValueError("IP-literal source URLs are not allowed; use an allowlisted hostname.")
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local and metadata hostnames are not allowed.")
    clean = urlunsplit(("https", parsed.netloc, parsed.path or "/", parsed.query, ""))
    return clean, host


def _date_from_headers(headers) -> str | None:
    raw = headers.get("Last-Modified")
    if raw:
        try:
            value = parsedate_to_datetime(raw)
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc).date().isoformat()
        except (TypeError, ValueError, OverflowError):
            pass
    return None


def _extract_meta_date(html: str) -> str | None:
    patterns = (
        r'<meta[^>]+(?:property|name)=["\'](?:article:modified_time|dateModified|last-modified|date)["\'][^>]+content=["\']([^"\']+)',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:article:modified_time|dateModified|last-modified|date)["\']',
    )
    for pattern in patterns:
        match = re.search(pattern, html, re.I)
        if match:
            raw = match.group(1).strip()
            try:
                return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
            except ValueError:
                try:
                    return parsedate_to_datetime(raw).date().isoformat()
                except (TypeError, ValueError, OverflowError):
                    continue
    return None


async def fetch_allowlisted_page(url: str, allowed_hosts: set[str]) -> dict:
    clean_url, host = normalize_url(url)
    normalized_hosts = {str(item).casefold().strip().rstrip(".") for item in allowed_hosts}
    if host not in normalized_hosts:
        raise ValueError(f"Domain {host} is not allowlisted by this server.")
    headers = {
        "User-Agent": "ASTRIX-KnowledgeResearch/1.0 (+owner-approved-source-fetch)",
        "Accept": "text/html,application/xhtml+xml;q=0.9",
    }
    connector = aiohttp.TCPConnector(limit=2, ttl_dns_cache=0, resolver=_PublicResolver())
    async with aiohttp.ClientSession(
        timeout=TIMEOUT, connector=connector, headers=headers,
        trust_env=False, raise_for_status=False,
    ) as session:
        async with session.get(clean_url, allow_redirects=False) as response:
            if response.status in {301, 302, 303, 307, 308}:
                raise ValueError("Redirects are blocked. Add the final HTTPS URL after allowlisting its domain.")
            if response.status != 200:
                raise ValueError(f"Source returned HTTP {response.status}.")
            content_type = response.headers.get("Content-Type", "").casefold()
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                raise ValueError("Only HTML pages are supported; PDF, JSON and binary files are not fetched.")
            declared = response.headers.get("Content-Length")
            if declared and declared.isdigit() and int(declared) > MAX_BYTES:
                raise ValueError("Source page exceeds the 750 KB safety limit.")
            body = await response.content.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("Source page exceeds the 750 KB safety limit.")
            encoding = response.charset or "utf-8"
            html = body.decode(encoding, errors="replace")
            parser = _TextExtractor()
            parser.feed(html)
            text = re.sub(r"[ \t]+", " ", " ".join(parser.parts))
            text = re.sub(r"\s+", " ", text).strip()[:MAX_TEXT_CHARS]
            if len(text) < 120:
                raise ValueError("The page did not contain enough readable text.")
            title = " ".join(parser.title_parts).strip()[:180] or host
            updated = _date_from_headers(response.headers) or _extract_meta_date(html)
            return {
                "url": clean_url,
                "host": host,
                "title": title,
                "text": text,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": updated,
                "http_last_modified": response.headers.get("Last-Modified"),
            }


_WORDS = re.compile(r"[\w'-]{3,}", re.UNICODE)
_NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|days?|hours?|coins?|shards?)?\b", re.I)


def compare_sources(pages: list[dict], query: str = "") -> dict:
    """Compare independent domains conservatively; flag disagreements, never decide truth."""
    domain_groups = {}
    for page in pages:
        domain_groups.setdefault(page["host"], page)
    unique = list(domain_groups.values())
    token_sets = [
        {token.casefold() for token in _WORDS.findall(page["text"])}
        for page in unique
    ]
    shared = set.intersection(*token_sets) if len(token_sets) >= 2 else set()
    common_terms = sorted(shared, key=lambda token: (-len(token), token))[:12]
    # Compare numbers only when the surrounding sentence context is similar.
    # Different unrelated numbers on a page are not evidence of a contradiction.
    numeric_claims = []
    for page in unique:
        claims = []
        for sentence in re.split(r"(?<=[.!?])\\s+", page["text"]):
            values = _NUMBER.findall(sentence)
            if not values:
                continue
            context = {token.casefold() for token in _WORDS.findall(sentence)}
            if len(context) >= 2:
                claims.append((page["host"], values[0].casefold(), context, sentence[:240]))
        numeric_claims.extend(claims)
    numeric_disagreement = []
    for index, left in enumerate(numeric_claims):
        for right in numeric_claims[index + 1:]:
            if left[0] == right[0] or left[1] == right[1]:
                continue
            overlap = len(left[2] & right[2]) / max(1, len(left[2] | right[2]))
            if overlap >= 0.35:
                numeric_disagreement.append({
                    "values": [left[1], right[1]],
                    "domains": [left[0], right[0]],
                    "context": [left[3], right[3]],
                })
                if len(numeric_disagreement) >= 8:
                    break
        if len(numeric_disagreement) >= 8:
            break
    freshness_rank = {"fresh": 0, "unknown": 1, "aging": 2, "stale": 3}
    freshness_values = []
    today = datetime.now(timezone.utc).date()
    for page in unique:
        raw = page.get("updated_at")
        try:
            updated = datetime.fromisoformat(raw).date() if raw else None
        except ValueError:
            updated = None
        if updated is None or (today - updated).days < -1:
            freshness_values.append("unknown")
        else:
            age = (today - updated).days
            freshness_values.append("fresh" if age <= 90 else "aging" if age <= 365 else "stale")
    freshness = max(freshness_values, key=lambda value: freshness_rank[value]) if freshness_values else "unknown"
    query_tokens = {token.casefold() for token in _WORDS.findall(query)}
    relevance = []
    if query_tokens:
        for page in unique:
            page_tokens = {token.casefold() for token in _WORDS.findall(page["text"])}
            relevance.append({
                "domain": page["host"],
                "query_term_coverage": round(len(query_tokens & page_tokens) / len(query_tokens), 3),
            })
    warnings = []
    if len(unique) < 2:
        warnings.append("Only one independent domain was retrieved; corroboration is unavailable.")
    if numeric_disagreement:
        warnings.append("Sources contain differing numeric values in similar sentence contexts. Manual claim-level comparison is required.")
    if relevance and all(item["query_term_coverage"] < 0.15 for item in relevance):
        warnings.append("Retrieved pages have weak lexical relevance to the pending question.")
    if freshness in {"aging", "stale", "unknown"}:
        warnings.append(f"Source freshness is {freshness}; check publication/update dates before approval.")
    return {
        "source_count": len(pages),
        "independent_domain_count": len(unique),
        "domains": [page["host"] for page in unique],
        "shared_terms": common_terms,
        "query_relevance": relevance,
        "numeric_disagreement": numeric_disagreement,
        "freshness": freshness,
        "warnings": warnings,
        "human_review_required": True,
        "auto_approved": False,
    }


def page_fingerprint(page: dict) -> str:
    """Stable digest of extracted page content, excluding retrieval timestamps."""
    normalized = " ".join(str(page.get("text", "")).casefold().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def page_freshness(updated_at: str | None) -> str:
    """Conservative age label; unknown dates are never treated as fresh."""
    try:
        updated = datetime.fromisoformat(str(updated_at)).date() if updated_at else None
    except ValueError:
        updated = None
    if updated is None:
        return "unknown"
    age = (datetime.now(timezone.utc).date() - updated).days
    if age < -1:
        return "unknown"
    return "fresh" if age <= 90 else "aging" if age <= 365 else "stale"
