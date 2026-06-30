import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


SERVER_FILE = Path(__file__).with_name("mcp_server.py")


async def _call_search_flights(
    from_city: str,
    to_city: str,
    depart_date: str,
    time_preference: str = "不限",
) -> dict:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_FILE)],
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(
                "search_flights",
                arguments={
                    "from_city": from_city,
                    "to_city": to_city,
                    "depart_date": depart_date,
                    "time_preference": time_preference,
                },
            )

            structured = getattr(result, "structuredContent", None)
            if structured:
                return structured

            for block in getattr(result, "content", []):
                text = getattr(block, "text", None)
                if not text:
                    continue
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    continue

    return {"flights": [], "warnings": ["MCP tool returned no usable content"]}


def search_flights_via_mcp(
    from_city: str,
    to_city: str,
    depart_date: str,
    time_preference: str = "不限",
) -> dict:
    return asyncio.run(
        _call_search_flights(
            from_city=from_city,
            to_city=to_city,
            depart_date=depart_date,
            time_preference=time_preference,
        )
    )
