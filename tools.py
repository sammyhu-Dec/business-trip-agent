import json
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv


load_dotenv()


CITY_AIRPORTS = {
    "北京": ["PEK", "PKX"],
    "上海": ["SHA", "PVG"],
    "广州": ["CAN"],
    "深圳": ["SZX"],
    "香港": ["HKG"],
    "成都": ["CTU", "TFU"],
    "武汉": ["WUH"],
    "珠海": ["ZUH"],
    "澳门": ["MFM"],
}

CACHE_FILE = Path(".cache/flights.json")


def _log(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def load_cache():
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not CACHE_FILE.exists():
        return {}
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_cache(data):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def make_cache_key(from_city, to_city, depart_date, time_preference):
    return f"{from_city}|{to_city}|{depart_date}|{time_preference}"


def parse_date(value):
    return datetime.strptime(value, "%Y-%m-%d").date()


def match_time(flight, pref):
    if pref == "不限":
        return True
    hour = int(flight["depart_time"].split("T", 1)[1].split(":", 1)[0])
    if pref == "早上":
        return 5 <= hour < 12
    if pref == "下午":
        return 12 <= hour < 18
    return hour >= 18 or hour < 5


def normalize(item, day, origin, destination):
    dep = item.get("departure", {})
    arr = item.get("arrival", {})
    return {
        "flight_no": item.get("flight", {}).get("iataNumber") or item.get("flight", {}).get("number"),
        "airline": item.get("airline", {}).get("name"),
        "depart_airport": (dep.get("iataCode") or origin).upper(),
        "arrive_airport": (arr.get("iataCode") or destination).upper(),
        "depart_time": f"{day}T{dep.get('scheduledTime')}:00" if dep.get("scheduledTime") else None,
        "arrive_time": f"{day}T{arr.get('scheduledTime')}:00" if arr.get("scheduledTime") else None,
    }


def search_flights(from_city, to_city, depart_date, time_preference="不限"):
    _log(
        f"[TOOLS] search_flights start: "
        f"from_city={from_city}, to_city={to_city}, "
        f"depart_date={depart_date}, time_preference={time_preference}"
    )
    api_key = os.getenv("AVIATIONSTACK_API_KEY")
    if not api_key:
        _log("[TOOLS] missing AVIATIONSTACK_API_KEY")
        return {"flights": [], "warnings": ["缺少 AVIATIONSTACK_API_KEY"]}

    cache = load_cache()
    cache_key = make_cache_key(from_city, to_city, depart_date, time_preference)
    if cache_key in cache:
        _log(f"[TOOLS] cache hit: key={cache_key}")
        return cache[cache_key]

    if parse_date(depart_date) <= date.today() + timedelta(days=7):
        _log("[TOOLS] date out of supported future window")
        return {"flights": [], "warnings": [f"flightsFuture 只支持查询 {(date.today() + timedelta(days=8)).isoformat()} 及之后的日期。"]}

    origins = CITY_AIRPORTS.get(from_city, ["PEK"])
    destinations = set(CITY_AIRPORTS.get(to_city, ["PVG"]))
    flights = []
    warnings = []

    for origin in origins:
        _log(f"[TOOLS] request airport={origin} -> {sorted(destinations)}")
        try:
            response = requests.get(
                "https://api.aviationstack.com/v1/flightsFuture",
                params={"access_key": api_key, "iataCode": origin, "type": "departure", "date": depart_date},
                timeout=20,
            )
            _log(f"[TOOLS] response status={response.status_code} for airport={origin}")
            response.raise_for_status()
        except Exception as exc:
            msg = str(exc).replace(api_key, "***")
            _log(f"[TOOLS] request failed: {msg}")
            warnings.append(msg)
            continue

        data = response.json().get("data", [])
        _log(f"[TOOLS] raw data count={len(data)} for airport={origin}")

        for item in data:
            arrival = (item.get("arrival", {}).get("iataCode") or "").upper()
            if arrival in destinations:
                flights.append(normalize(item, depart_date, origin, arrival))

        _log(f"[TOOLS] matched flights={len(flights)} after airport={origin}")
        if flights:
            break

    flights.sort(key=lambda f: f.get("depart_time") or "")
    filtered = [f for f in flights if f.get("depart_time") and match_time(f, time_preference)]
    _log(f"[TOOLS] sorted flights={len(flights)}, filtered flights={len(filtered)}")
    result = {"flights": filtered or flights[:10], "warnings": warnings}
    if result["flights"]:
        _log(f"[TOOLS] saving cache: key={cache_key}, flights={len(result['flights'])}")
        cache[cache_key] = result
        save_cache(cache)
    return result
