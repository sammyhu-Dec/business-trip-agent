import re
from datetime import date
import json

from llm_client import classify_intent, extract_trip_context, general_answer, generate_final_answer
from mcp_client import search_flights_via_mcp
from skill_loader import load_skill_text


CITIES = ["北京", "上海", "广州", "深圳", "香港", "成都", "武汉", "珠海", "澳门"]
CARGO_WORDS = ["dhl", "cargo", "fedex", "ups", "货运"]


def parse_dates(text):
    matches = re.findall(r"(?:(20\d{2})年)?(\d{1,2})月(\d{1,2})日", text)
    result = []
    for year, month, day in matches[:2]:
        y = int(year) if year else date.today().year
        result.append(date(y, int(month), int(day)).isoformat())
    return result


def parse_cities(text):
    pattern = "|".join(CITIES)
    match = re.search(rf"从(?P<from>{pattern}).*?(?:去|到)(?P<to>{pattern})", text)
    if match:
        return match.group("from"), match.group("to")
    found = [city for city in CITIES if city in text]
    return (found[0], found[1]) if len(found) >= 2 else ("北京", "上海")


def pick_flight(result):
    for flight in result.get("flights", []):
        airline = (flight.get("airline") or "").lower()
        if flight.get("flight_no") and all(word not in airline for word in CARGO_WORDS):
            return flight
    return None


def format_section(title, flight, result, day):
    if not flight:
        reason = "；".join(result.get("warnings", [])) or "未获取到可用航班"
        return f"{title}\n- 航班号：未获取到\n- 说明：{reason}\n- 请求日期：{day}"

    return "\n".join(
        [
            title,
            f"- 航班号：{flight.get('flight_no')}",
            f"- 航空公司：{flight.get('airline')}",
            f"- 出发机场：{flight.get('depart_airport')}",
            f"- 到达机场：{flight.get('arrive_airport')}",
            f"- 出发时间：{flight.get('depart_time')}",
            f"- 到达时间：{flight.get('arrive_time')}",
        ]
    )


def perceive(query, outbound_pref, return_pref):
    from_city, to_city = parse_cities(query)
    dates = parse_dates(query)
    context = {
        "query": query,
        "from_city": from_city,
        "to_city": to_city,
        "depart_date": dates[0] if dates else None,
        "return_date": dates[1] if len(dates) > 1 else None,
        "outbound_pref": outbound_pref,
        "return_pref": return_pref,
    }
    print(f"[AGENT] fallback perceive context={context}")
    return context


def build_context(query, outbound_pref, return_pref, skill_text):
    fallback = perceive(query, outbound_pref, return_pref)
    try:
        context = extract_trip_context(
            query=query,
            skill_text=skill_text,
            outbound_pref=outbound_pref,
            return_pref=return_pref,
        )
        print(f"[AGENT] llm context={context}")
    except Exception:
        print("[AGENT] llm context failed, using fallback context")
        return fallback

    context["query"] = query
    context["from_city"] = context.get("from_city") or fallback["from_city"]
    context["to_city"] = context.get("to_city") or fallback["to_city"]
    context["depart_date"] = context.get("depart_date") or fallback["depart_date"]
    context["return_date"] = context.get("return_date") or fallback["return_date"]
    context["outbound_pref"] = context.get("outbound_pref") or outbound_pref or fallback["outbound_pref"]
    context["return_pref"] = context.get("return_pref") or return_pref or fallback["return_pref"]
    print(f"[AGENT] merged context={context}")
    return context


def plan_tasks(context):
    plan = {
        "outbound": {
            "from_city": context["from_city"],
            "to_city": context["to_city"],
            "depart_date": context["depart_date"],
            "time_preference": context["outbound_pref"],
        },
        "return": {
            "from_city": context["to_city"],
            "to_city": context["from_city"],
            "depart_date": context["return_date"],
            "time_preference": context["return_pref"],
        },
    }
    print(f"[AGENT] plan={plan}")
    return plan


def execute_plan(plan):
    print(f"[MCP CALL] outbound args={plan['outbound']}")
    outbound = search_flights_via_mcp(**plan["outbound"])
    print(
        f"[MCP CALL] outbound result count={len(outbound.get('flights', []))}, "
        f"warnings={outbound.get('warnings', [])}"
    )

    print(f"[MCP CALL] return args={plan['return']}")
    inbound = search_flights_via_mcp(**plan["return"])
    print(
        f"[MCP CALL] return result count={len(inbound.get('flights', []))}, "
        f"warnings={inbound.get('warnings', [])}"
    )

    return {
        "outbound": outbound,
        "return": inbound,
    }


def render_fallback(memory):
    ctx = memory["context"]
    outbound = memory["results"]["outbound"]
    inbound = memory["results"]["return"]

    return "\n".join(
        [
            "1. Trip summary",
            f"- 出发城市：{ctx['from_city']}",
            f"- 到达城市：{ctx['to_city']}",
            f"- 去程日期：{ctx['depart_date']}",
            f"- 返程日期：{ctx['return_date']}",
            f"- 去程时间偏好：{ctx['outbound_pref']}",
            f"- 返程时间偏好：{ctx['return_pref']}",
            "",
            format_section("2. Outbound flight", pick_flight(outbound), outbound, ctx["depart_date"]),
            "",
            format_section("3. Return flight", pick_flight(inbound), inbound, ctx["return_date"]),
        ]
    )


def render_with_llm(memory):
    context = memory["context"]
    compact_context = {
        "from_city": context["from_city"],
        "to_city": context["to_city"],
        "depart_date": context["depart_date"],
        "return_date": context["return_date"],
        "outbound_pref": context["outbound_pref"],
        "return_pref": context["return_pref"],
    }
    compact_results = {
        "outbound": {
            "selected_flight": pick_flight(memory["results"]["outbound"]),
            "warnings": memory["results"]["outbound"].get("warnings", []),
        },
        "return": {
            "selected_flight": pick_flight(memory["results"]["return"]),
            "warnings": memory["results"]["return"].get("warnings", []),
        },
    }
    print(f"[AGENT] llm compact_context={compact_context}")
    print(f"[AGENT] llm compact_results={json.dumps(compact_results, ensure_ascii=False)}")
    answer = generate_final_answer(compact_context, compact_results)
    return "[LLM OUTPUT]\n" + answer


def detect_intent(query):
    try:
        intent = classify_intent(query)
        print(f"[AGENT] detected intent={intent}")
        return intent
    except Exception as exc:
        print(f"[LLM intent classify failed] {exc}")
        return "general"


def run_agent(query, outbound_pref="不限", return_pref="不限", intent=None):
    intent = intent or detect_intent(query)
    print(f"[AGENT] run_agent with intent={intent}")

    if intent != "flight_trip":
        print("[AGENT] route -> general_answer")
        return general_answer(query)

    print("[AGENT] route -> flight skill + MCP tools")
    skill_text = load_skill_text("skills/business-trip-planner/SKILL.md")
    print("[SKILL] loaded: business-trip-planner")
    print("[SKILL] path=skills/business-trip-planner/SKILL.md")
    memory = {
        "skill": skill_text,
        "context": build_context(query, outbound_pref, return_pref, skill_text),
    }

    context = memory["context"]
    missing = []
    if not context.get("depart_date"):
        missing.append("去程日期")
    if not context.get("return_date"):
        missing.append("返程日期")
    if missing:
        return f"未能准确识别{'、'.join(missing)}，请使用“2026年4月26日”或“4月26日”这样的格式重新输入。"

    memory["plan"] = plan_tasks(memory["context"])
    memory["results"] = execute_plan(memory["plan"])

    try:
        print("[AGENT] render -> LLM")
        return render_with_llm(memory)
    except Exception as exc:
        print(f"[LLM final answer failed] {exc}")
        print("[AGENT] render -> fallback")
        return render_fallback(memory)
