import os

from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()


def main():
    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL", "rag_answer")

    if not api_key:
        raise ValueError("缺少 LLM_API_KEY，请先在 .env 中配置。")
    if not base_url:
        raise ValueError("缺少 LLM_BASE_URL，请先在 .env 中配置。")

    client = OpenAI(
        api_key=api_key,
        base_url=base_url,
    )

    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "请回复：连接成功"}],
        temperature=0,
    )

    print(resp.choices[0].message.content)


if __name__ == "__main__":
    main()
