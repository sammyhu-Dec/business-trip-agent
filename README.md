# Business Trip Agent

一个用于演示 **LLM + Agent + Skill + MCP + Tool** 协作链路的出差航班规划 Demo。

用户可以输入自然语言需求，程序会先判断是否属于航班出行规划。如果是航班需求，Agent 会读取 Skill 规则、提取行程信息、通过 MCP 调用真实航班查询工具，并基于工具返回结果生成去程和返程建议。如果不是航班需求，程序会走通用 LLM 问答。

## 功能

- 意图识别：区分 `flight_trip` 和 `general`
- 行程解析：提取出发城市、到达城市、去程日期、返程日期和时间偏好
- Skill 约束：使用 `skills/business-trip-planner/SKILL.md` 定义航班选择规则
- MCP 调用：通过 `mcp_client.py -> mcp_server.py` 调用 `search_flights` 工具
- 航班查询：使用 Aviationstack `flightsFuture` 接口查询未来航班
- 结果生成：LLM 只基于真实工具结果输出出行建议
- 本地缓存：成功查询的航班结果会缓存到 `.cache/flights.json`

## 项目结构

```text
business-trip-agent/
├── main.py
├── agent_loop.py
├── llm_client.py
├── mcp_client.py
├── mcp_server.py
├── tools.py
├── skill_loader.py
├── verify_llm.py
├── requirements.txt
├── .env.example
├── skills/
│   └── business-trip-planner/
│       └── SKILL.md
├── img/
│   ├── agent-flow.png
│   └── demo-result.png
└── README.md
```

`verify_llm.py` 是可选验证脚本，用来确认 `.env` 里的 LLM 配置是否可用。它不是主流程必需文件，但建议保留在仓库里，方便克隆后排查配置问题。

## 运行环境

建议使用 Python 3.10+。当前项目在 Python 3.12 下做过语法检查。

安装依赖：

```bash
python3 -m pip install -r requirements.txt
```

## 配置环境变量

复制示例配置：

```bash
cp .env.example .env
```

然后填写自己的密钥和模型配置：

```env
AVIATIONSTACK_API_KEY=your_aviationstack_api_key
LLM_API_KEY=your_llm_api_key
LLM_BASE_URL=https://your-llm-provider.example/v1
LLM_MODEL=rag_answer
```

说明：

- `AVIATIONSTACK_API_KEY` 用于查询真实航班数据
- `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 用于调用 OpenAI-compatible Chat Completions 接口
- `.env` 已加入 `.gitignore`，不要提交真实密钥

## 验证 LLM 配置

可选执行：

```bash
python3 verify_llm.py
```

如果配置正确，会返回类似“连接成功”的模型响应。

## 启动

```bash
python3 main.py
```

程序会提示输入问题或需求。示例：

```text
请输入问题或需求：帮我安排2026年7月15日从香港去上海，2026年7月18日返程，查一下航班。
去程时间（早上/下午/晚上，直接回车为不限）：下午
返程时间（早上/下午/晚上，直接回车为不限）：早上
```

直接回车时，程序会自动生成一个距离当前日期足够远的默认航班查询，避免默认日期过期。

## 查询限制

Aviationstack `flightsFuture` 通常只适合查询距离当前日期大于 7 天的未来航班。

如果查询日期太近，程序会返回类似下面的提示：

```text
flightsFuture 只支持查询 YYYY-MM-DD 及之后的日期。
```

## Agent 流程

```text
用户输入
  -> LLM 意图识别
  -> flight_trip: 读取 Skill 并抽取行程上下文
  -> 拆分去程和返程任务
  -> MCP Client 启动 MCP Server
  -> MCP Tool 调用 Aviationstack
  -> Agent 选择非货运航班
  -> LLM 基于真实工具结果生成回答
```

非航班问题会直接走通用 LLM 回答。

## 常见问题

### ModuleNotFoundError: No module named 'mcp'

请先安装依赖：

```bash
python3 -m pip install -r requirements.txt
```

### 缺少 AVIATIONSTACK_API_KEY

请在 `.env` 中配置 Aviationstack API Key。

### 缺少 LLM_API_KEY 或 LLM_BASE_URL

请在 `.env` 中配置 OpenAI-compatible 模型服务。可以先运行：

```bash
python3 verify_llm.py
```

### 输出“未获取到”

常见原因：

- 查询日期距离当前日期不足 8 天
- API Key 无效或接口限流
- 当前路线或时间偏好下没有返回航班
- Aviationstack 未覆盖对应日期或航线

## 适合扩展的方向

- 增加酒店查询 Tool
- 增加天气查询 Tool
- 增加预算和报销规则
- 增加多轮对话记忆
- 增加更多 MCP Tools
