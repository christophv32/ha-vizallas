"""Reads the real feed once: python -m tests.live"""
import asyncio
from datetime import datetime, timezone
import importlib
from pathlib import Path
import sys
import types

import aiohttp

# without the package's __init__, which needs Home Assistant
package = types.ModuleType("water")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components/vizallas")]
sys.modules["water"] = package
api = importlib.import_module("water.api")
stations = importlib.import_module("water.stations")


async def main():
    async with aiohttp.ClientSession() as session:
        feed = await api.fetch_feed(session, datetime.now(timezone.utc))
    print("gauges:", len(feed))
    for key in ("Budapest|891", "Szeged|1009", "Balaton átlag|155"):
        print(key, feed[key]["szint"], feed[key]["ido"])
    missing = [f"{n}|{h}" for n, h in stations.STATIONS if f"{n}|{h}" not in feed]
    print("known gauges missing from the feed:", missing)


def chain():
    """Which intermediate certificate does the server leave out?"""
    import re
    import subprocess
    import urllib.request

    run = lambda *a, i=None: subprocess.run(a, input=i, capture_output=True).stdout
    raw = run("openssl", "s_client", "-connect", "www.vizugy.hu:443", "-servername", "www.vizugy.hu", "-showcerts", i=b"")
    print(re.sub(r"-----BEGIN.*?-----END CERTIFICATE-----", "[cert]", raw.decode(), flags=re.S)[:1500])
    cert = re.search(rb"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", raw, re.S)[0]
    for url in re.findall(r"CA Issuers - URI:(\S+)", run("openssl", "x509", "-noout", "-text", i=cert).decode()):
        data = urllib.request.urlopen(url, timeout=30).read()
        form = "PEM" if b"BEGIN" in data else "DER"
        print(url)
        print(run("openssl", "x509", "-inform", form, "-subject", "-issuer", "-dates", "-fingerprint", "-sha256", i=data).decode())


chain()
asyncio.run(main())
