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
    """Follow the issuers of the server's certificate up to a root that Python knows."""
    import re
    import ssl
    import subprocess
    import urllib.request

    import certifi

    run = lambda *a, i=None: subprocess.run(a, input=i, capture_output=True).stdout
    raw = run("openssl", "s_client", "-connect", "www.vizugy.hu:443", "-servername", "www.vizugy.hu", i=b"")
    cert = re.search(rb"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", raw, re.S)[0]
    pems = []
    for _ in range(4):
        text = run("openssl", "x509", "-noout", "-text", i=cert).decode()
        urls = re.findall(r"CA Issuers - URI:(\S+)", text)
        print("ISSUERS", urls)
        if not urls:
            break
        data = urllib.request.urlopen(urls[0], timeout=30).read()
        cert = run("openssl", "x509", "-inform", "PEM" if b"BEGIN" in data else "DER", i=data)
        print(run("openssl", "x509", "-noout", "-subject", "-issuer", "-enddate", i=cert).decode())
        pems.append(cert.decode())
        context = ssl.create_default_context(cafile=certifi.where())
        context.load_verify_locations(cadata="".join(pems))
        try:
            page = urllib.request.urlopen("https://www.vizugy.hu/rss/?type=1", context=context, timeout=60)
            print("DOWNLOAD OK", page.status, "with", len(pems))
            break
        except Exception as err:
            print("not enough yet:", err)
    print("PEMS-BEGIN")
    print("".join(pems))
    print("PEMS-END")


chain()
