import sys

from mcp.server.fastmcp import FastMCP

from tools import search_flights as search_flights_impl


mcp = FastMCP("flight-mcp-server")


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


@mcp.tool()
def search_flights(
    from_city: str,
    to_city: str,
    depart_date: str,
    time_preference: str = "不限",
) -> dict:
    _log(
        f"[MCP SERVER] search_flights called: "
        f"from_city={from_city}, to_city={to_city}, "
        f"depart_date={depart_date}, time_preference={time_preference}"
    )
    result = search_flights_impl(
        from_city=from_city,
        to_city=to_city,
        depart_date=depart_date,
        time_preference=time_preference,
    )
    _log(
        f"[MCP SERVER] search_flights result: "
        f"flights={len(result.get('flights', []))}, warnings={result.get('warnings', [])}"
    )
    return result


if __name__ == "__main__":
    mcp.run()
