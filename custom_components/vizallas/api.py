"""Reads the official RSS feed of the Hungarian water authority with the water levels.

The terms in the feed allow its use if www.vizugy.hu is named and linked as the source. It has the last
reading of about a thousand gauges, so the history is collected by the integration itself.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import html
import re
import ssl
from typing import Any
from zoneinfo import ZoneInfo

import aiohttp

from .certs import feed_ssl_context

FEED_URL = "https://www.vizugy.hu/rss/?type=1"
_LOCAL = ZoneInfo("Europe/Budapest")
_TIMEOUT = aiohttp.ClientTimeout(total=60)
_ITEM = re.compile(r"<item>(.*?)</item>", re.S)
_TITLE = re.compile(r"<title>(.*?):\s*(-?\d+)\s*cm\s*-\s*LNV:\s*(-?\d*)\s*cm\s*</title>", re.S)
_DATE = re.compile(r"<pubDate>(.*?)</pubDate>", re.S)


_context: ssl.SSLContext | None = None


class WaterApiError(Exception):
    """The feed did not answer or is not usable."""


def parse_feed(text: str, now: datetime) -> dict[str, dict[str, Any]]:
    """Last readings by gauge key: ``{"Budapest|891": {"nev", "lnv", "ido", "szint"}}``."""
    out: dict[str, dict[str, Any]] = {}
    for item in _ITEM.findall(text):
        title, date = _TITLE.search(item), _DATE.search(item)
        if not title or not date:
            continue  # a gauge without a value
        try:
            # Hungarian local time, but the offset written after it is sometimes wrong (+0300)
            when = parsedate_to_datetime(date[1].strip()).replace(tzinfo=_LOCAL)
        except ValueError:
            continue
        if when > now + timedelta(hours=1):
            continue
        name = " ".join(html.unescape(title[1]).split())
        record = int(title[3] or 0)
        reading = {"nev": name, "lnv": record or None, "ido": when, "szint": float(title[2])}
        key = f"{name}|{record}"
        if key not in out or out[key]["ido"] < when:
            out[key] = reading
    if not out:
        raise WaterApiError("no readings in the feed")
    return out


async def fetch_feed(session: aiohttp.ClientSession, now: datetime) -> dict[str, dict[str, Any]]:
    global _context  # noqa: PLW0603 - built once, it reads the certificate store
    if _context is None:
        _context = await asyncio.get_running_loop().run_in_executor(None, feed_ssl_context)
    try:
        async with session.get(FEED_URL, timeout=_TIMEOUT, ssl=_context) as resp:
            resp.raise_for_status()
            text = (await resp.read()).decode("utf-8", errors="replace")
    except (aiohttp.ClientError, asyncio.TimeoutError) as err:
        raise WaterApiError(f"{type(err).__name__}: {err}") from err
    return parse_feed(text, now)
