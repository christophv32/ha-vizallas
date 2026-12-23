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


asyncio.run(main())
