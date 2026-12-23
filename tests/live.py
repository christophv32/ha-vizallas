"""Reads the real service once: python tests/live.py"""
import asyncio
import importlib.util
from pathlib import Path

import aiohttp

spec = importlib.util.spec_from_file_location("api", Path(__file__).parents[1] / "custom_components/vizallas/api.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


async def main():
    # the same User-Agent that Home Assistant sends
    async with aiohttp.ClientSession(headers={"User-Agent": "HomeAssistant/2026.12.0 aiohttp/3 Python/3.13"}) as session:
        for url in (api.TOKEN_URL, "https://data.vizugy.hu/", api.STATIONS_URL):
            async with session.get(url) as resp:
                print(resp.status, url, dict(resp.headers), (await resp.text())[:400].replace("\n", " "))
        client = api.WaterApi(session)
        print("stations:", len(await client.stations()))
        for kind in (api.LEVEL, api.TEMPERATURE, api.DISCHARGE):
            data = await client.series([1026, 2275, 142300], kind, 2)
            print(kind, {k: (len(v), v[-1] if v else None) for k, v in data.items()})


asyncio.run(main())
