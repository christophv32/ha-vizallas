"""Reads the real service once: python tests/live.py"""
import asyncio
import importlib.util
from pathlib import Path

import aiohttp

spec = importlib.util.spec_from_file_location("api", Path(__file__).parents[1] / "custom_components/vizallas/api.py")
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


async def main():
    async with aiohttp.ClientSession() as session:
        client = api.WaterApi(session)
        print("stations:", len(await client.stations()))
        for kind in (api.LEVEL, api.TEMPERATURE, api.DISCHARGE):
            data = await client.series([1026, 2275, 142300], kind, 2)
            print(kind, {k: (len(v), v[-1] if v else None) for k, v in data.items()})


asyncio.run(main())
