import json
import os

import requests
from dotenv import load_dotenv


load_dotenv()


def _get_config():
    return {
        "api_key": os.getenv("LLM_API_KEY", "").strip(),
        "base_url": os.getenv("LLM_BASE_URL", "").rstrip("/"),
        "model": os.getenv("LLM_MODEL", "rag_answer").strip() or "rag_answer",
    }


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def _raise_with_response(response: requests.Response):
    try:
        body = response.json()
        detail = json.dumps(body, ensure_ascii=False)
    except Exception:
        detail = response.text.strip()
    raise RuntimeError(f"LLM request failed: status={response.status_code}, body={detail}")


def chat(model: str, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
    config = _get_config()
    if not config["api_key"]:
        raise ValueError("缺少 LLM_API_KEY")
    if not config["base_url"]:
        raise ValueError("缺少 LLM_BASE_URL")

    response = requests.post(
        f"{config['base_url']}/chat/completions",
        headers={
            "Authorization": f"Bearer {config['api_key']}",
            "Content-Type": "application/json",
        },
        json={
            "model": model or config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        },
        timeout=60,
    )
    if not response.ok:
        _raise_with_response(response)
    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def classify_intent(query: str) -> str:
    prompt = f"""
请判断用户问题是否属于“航班出行规划”。

如果用户在询问航班、航空行程、出发城市、到达城市、出发日期、返程日期、机票路线规划，返回 flight_trip。
其他任何问题都返回 general。

只返回以下两个值之一，不要输出解释：
- flight_trip
- general

用户问题：
{query}
""".strip()

    answer = chat(
        model=_get_config()["model"],
        system_prompt="你是一个意图分类器，只能返回 flight_trip 或 general。",
        user_prompt=prompt,
        temperature=0,
    ).strip().lower()

    return "flight_trip" if "flight_trip" in answer else "general"


def general_answer(query: str) -> str:
    return chat(
        model=_get_config()["model"],
        system_prompt="你是一个通用中文助手。请直接、准确地回答用户问题。",
        user_prompt=query,
        temperature=0.3,
    )


def extract_trip_context(query: str, skill_text: str, outbound_pref: str = "不限", return_pref: str = "不限") -> dict:
    prompt = f"""
你是一个出行任务解析器。请根据用户输入，提取以下字段，并且只返回 JSON：
- from_city
- to_city
- depart_date
- return_date
- outbound_pref
- return_pref

要求：
1. 日期统一输出为 YYYY-MM-DD
2. 如果用户没有明确写时间偏好，则使用传入默认值
3. 只返回一个 JSON 对象，不要输出解释

Skill:
{skill_text}

默认时间偏好：
- outbound_pref: {outbound_pref}
- return_pref: {return_pref}

用户输入：
{query}
""".strip()

    text = chat(
        model=_get_config()["model"],
        system_prompt="你是一个严谨的信息抽取器，只能返回合法 JSON。",
        user_prompt=prompt,
        temperature=0,
    )

    data = json.loads(_strip_code_fence(text))
    return {
        "query": query,
        "from_city": data.get("from_city", ""),
        "to_city": data.get("to_city", ""),
        "depart_date": data.get("depart_date", ""),
        "return_date": data.get("return_date", ""),
        "outbound_pref": data.get("outbound_pref") or outbound_pref,
        "return_pref": data.get("return_pref") or return_pref,
    }


def generate_final_answer(context: dict, results: dict) -> str:
    outbound = results.get("outbound", {})
    inbound = results.get("return", {})
    outbound_flight = outbound.get("selected_flight")
    return_flight = inbound.get("selected_flight")
    outbound_warnings = outbound.get("warnings", [])
    return_warnings = inbound.get("warnings", [])

    prompt = f"""
请基于以下真实工具结果，生成一份简洁、可信的中文出行建议。

要求：
1. 不要编造航班号
2. 如果某段航班没有结果，明确写“未获取到”
3. 输出包含：
   - Trip summary
   - Outbound flight
   - Return flight
4. 如果有 warning，可以在对应航段后简短说明

上下文：
- 出发城市：{context.get("from_city")}
- 到达城市：{context.get("to_city")}
- 去程日期：{context.get("depart_date")}
- 返程日期：{context.get("return_date")}
- 去程时间偏好：{context.get("outbound_pref")}
- 返程时间偏好：{context.get("return_pref")}

去程航班：
{json.dumps(outbound_flight, ensure_ascii=False) if outbound_flight else "未获取到"}

去程 warnings：
{json.dumps(outbound_warnings, ensure_ascii=False)}

返程航班：
{json.dumps(return_flight, ensure_ascii=False) if return_flight else "未获取到"}

返程 warnings：
{json.dumps(return_warnings, ensure_ascii=False)}
""".strip()

    return chat(
        model=_get_config()["model"],
        system_prompt="你是一个出行助手，只能基于提供的真实结果回答。",
        user_prompt=prompt,
        temperature=0.2,
    )
