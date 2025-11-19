# OKX 模拟盘 + 百炼模型 启动指南

本指南帮助你在本地快速启动 AIAutoDeal，接入 **OKX 模拟盘** 作为券商执行端，以及 **阿里云百炼（DashScope）** 的 DeepSeek/Qwen 模型作为 AI 交易员。完成后可通过前端实时看到净值曲线、下单日志与交易详情。

---

## 1. 前置条件

| 组件 | 版本建议 | 说明 |
| --- | --- | --- |
| Python | 3.11.x | 建议使用 `pyenv` 或系统自带 3.11 |
| Poetry | ≥ 1.7 | 负责 Python 依赖管理 |
| Node.js | ≥ 20 | Next.js 前端构建与开发 |
| npm | ≥ 10 | 与 Node 搭配使用 |
| Docker + Docker Compose | 最新 | 用于启动 Postgres（可选，亦可使用自有数据库） |

> 若使用 Windows，建议在 PowerShell 7+ 或 WSL 环境下执行命令。

---

## 2. 环境变量配置

1. 复制模板：
   ```bash
   cp .env.example .env
   ```

2. 打开 `.env`，确认或修改以下关键项：

```bash
# =================== 基础设置 ===================
AIAUTODEAL_ENVIRONMENT=local
AIAUTODEAL_API_HOST=0.0.0.0
AIAUTODEAL_API_PORT=8080

# =================== 数据库（Postgres） ===================
DATABASE_SYNC_DSN=postgresql+psycopg://postgres:123456@localhost:5432/aiautodeal
DATABASE_ASYNC_DSN=postgresql+asyncpg://postgres:123456@localhost:5432/aiautodeal

# =================== 券商：OKX 模拟盘 ===================
BROKER_TYPE=okx
BROKER_OKX_API_KEY=你的OKX测试网APIKey
BROKER_OKX_SECRET_KEY=你的OKX测试网Secret
BROKER_OKX_PASSWORD=你的OKX测试网Passphrase
BROKER_OKX_TESTNET=True
BROKER_OKX_MARKET_TYPE=spot   # 可按需改成 swap / futures / option

# =================== AI 模型：阿里云百炼 ===================
AI_MODEL_PROVIDER=newapi
AI_NEWAPI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
AI_NEWAPI_API_KEY=你的DashScope API Key
AI_MODEL_NAME=deepseek-v3.2-exp    # DeepSeek 交易员默认使用
AI_MAX_TOKENS=900
AI_TEMPERATURE=0.2
# 如需显式指定 Qwen 模型，可加：AI_TRADER_QWEN_MODEL=qwen3-max

# =================== AI 交易员运行时 ===================
AI_TRADER_ENABLED=true
AI_TRADER_POLL_INTERVAL_SEC=120    # 调小以便快速看到效果
AI_TRADER_MAX_PARALLEL_TRADERS=2   # 同时拉起 DeepSeek + Qwen
AI_TRADER_MIN_CONFIDENCE=0.55
```

> ⚠️ DashScope 需要同一账号已开通 `deepseek-v3.2-exp` 与 `qwen3-max` 模型；OKX Passphrase（密码）为必填项，且测试网与实盘需使用不同的 Key。

---

## 3. 安装依赖

```bash
# 安装 Python 依赖
poetry install

# 安装前端依赖（首次需要）
cd web
npm install
cd ..
```

---

## 4. 启动基础设施

### 4.1 使用 Docker 启动 Postgres（推荐）

```bash
docker compose up -d postgres
# 或者旧版本：docker-compose up -d postgres
```

首次启动建议等待 5-10 秒，确保数据库就绪。

### 4.2 初始化数据库

```bash
poetry run python -m scripts.bootstrap_db
```

如需快速加载演示数据（排行榜、日志），可执行：

```bash
poetry run python scripts/seed_sample_account.py
poetry run python scripts/seed_sample_trades.py
poetry run python scripts/seed_sample_ai_logs.py
```

---

## 5. 一键启动前后端

### 5.1 使用脚本（推荐）

```bash
poetry run python scripts/dev_up.py
```

脚本会：
1. 尝试确保 Docker Postgres 就绪（若失败会给出提示，可忽略）。
2. 执行数据库建表与种子数据脚本（如已初始化可加 `--skip-bootstrap`）。
3. 启动 FastAPI（http://localhost:8080）与 Next.js 前端（http://localhost:5173）。

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--skip-docker` | 已手动启动数据库时可跳过 docker 步骤 |
| `--skip-bootstrap` | 不重复执行建表与种子脚本 |
| `--no-frontend` / `--no-backend` | 仅启动其中一个服务 |

Windows 用户可运行：
```powershell
./scripts/dev_up.ps1
```

macOS/Linux 也可直接执行：
```bash
./scripts/dev_up.sh
```

### 5.2 手动启动（可选）

若想分开控制：

```bash
# 后端
poetry run python scripts/run_api.py

# 前端
cd web
npm run dev
```

---

## 6. 验证启动状态

1. **API 健康检查**  
   浏览器或命令行访问：
   ```bash
   curl http://localhost:8080/healthz
   ```
   返回 `{"status":"ok","environment":"local"}` 表示后端正常。

2. **前端 LIVE 面板**  
   打开 http://localhost:5173 可以看到：
   - 顶部行情卡片（来自 `/market/price`）；
   - 左侧净值曲线 + PnL/Drawdown 指标（来自 `/metrics/series`）；
   - 右侧模型活动面板（来自 `/ai/logs`）；
   - 底部排行榜（`/metrics/leaderboard`）。

3. **AI 交易员运行情况**  
   - FastAPI 日志会输出 `Starting AI trader runtime with 2 profiles`；
   - 数据库中 `ai_trader_log` 表会持续新增 `PROMPT / DECISION / EXECUTION / FILL` 等记录；
   - 若配置成功，可在前端 1~2 个轮询周期内看到 DeepSeek/Qwen 的最新订单和日志。

---

## 7. 常见问题排查

| 问题 | 可能原因 | 解决办法 |
| --- | --- | --- |
| `LLM call failed` | DashScope Key 失效或模型未开通 | 检查 `.env` 中 Key 是否正确、账户是否有额度；必要时在日志中查看返回的 HTTP 状态 |
| `Risk engine requested cooldown` | 同一交易员短时间内重复下单 | 可调低 `cooldown_seconds` 或 `AI_TRADER_POLL_INTERVAL_SEC`；确认市价数据是否正常 |
| 前端无净值曲线 | 无成交数据 | 等待交易员下单或执行 `seed_sample_trades.py` 填充演示数据 |
| OKX 下单失败 | API 权限不足 / 市场类型不匹配 | 确认测试网 API 权限、`BROKER_OKX_MARKET_TYPE` 与交易品种一致；必要时减小下单量 |

---

## 8. 下一步建议

- 将 `AI_TRADER_POLL_INTERVAL_SEC` 调回 300 秒以上，避免频繁调用模型造成费用压力。
- 如需对接真实行情，可在 `.env` 中配置 `MARKETDATA_POLYGON_API_KEY` 或替换为自建行情源。
- 结合 `docs/ai_traders.md`，根据自身策略调整 `aiautodeal/traders/profiles.py` 中的 persona、交易标的和风险控制。
- 通过 `scripts/seed_sample_trades.py` 与实际交易数据对比，验证排行榜和曲线的准确性。

祝你交易顺利，调试愉快！

