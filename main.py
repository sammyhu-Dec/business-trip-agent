from datetime import date, timedelta

from agent_loop import detect_intent, run_agent


def default_query():
    depart_date = date.today() + timedelta(days=14)
    return_date = date.today() + timedelta(days=17)
    return (
        f"帮我安排{depart_date.year}年{depart_date.month}月{depart_date.day}日"
        f"从香港去上海，{return_date.year}年{return_date.month}月{return_date.day}日返程，查一下航班。"
    )


def ask_time_pref(label):
    value = input(f"{label}时间（早上/下午/晚上，直接回车为不限）：").strip()
    return value if value in {"早上", "下午", "晚上"} else "不限"


def main():
    query = input("请输入问题或需求：").strip()
    if not query:
        query = default_query()

    intent = detect_intent(query)
    if intent == "flight_trip":
        result = run_agent(
            query,
            outbound_pref=ask_time_pref("去程"),
            return_pref=ask_time_pref("返程"),
            intent=intent,
        )
    else:
        result = run_agent(query, intent=intent)

    print("\n" + "=" * 50)
    print(result)
    print("=" * 50)


if __name__ == "__main__":
    main()
