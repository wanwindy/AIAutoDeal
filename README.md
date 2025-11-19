# AIAutoDeal

> 如果需要英文说明，请查看 [README_EN.md](README_EN.md)。

AIAutoDeal 是一个借鉴 nof1.ai / Alpha Arena 的 AI 自动交易平台原型，提供从行情、策略意图、风控审批、订单执行到实时监控的最小可行骨架，强调模块化、可观察与快速迭代。

## 核心特性
- **模块化服务**：`adapters`、`risk`、`execution`、`monitoring`、`web` 等目录相互解耦，可按需替换为真实券商、实时行情或第三方监控组件。
- **统一事件流**：内置可降级的 Kafka 抽象，支持 signal / order / metrics 广播，本地调试默认退化为日志模式。
- **风控与审计**：仓位集中度、杠杆、TTL 等规则写入数据库，同时保留 AI Trader 全链路日志，方便复盘与追责。
- **Next.js 可视化**：`/metrics/leaderboard`、`/metrics/series`、`/ai/logs` API 驱动 LIVE / Leaderboard / ModelChat 页面，支持实时/Mock 数据切换。
- **一键脚本**：`scripts/dev_up.py` 处理 docker (Postgres)、建表、灌演示数据以及启动 FastAPI + Next.js，覆盖 Windows / macOS / Linux。

## 目录结构
```
aiautodeal/
  adapters/  agent/  api/
  db/  events/  execution/  monitoring/  risk/  strategy/
docs/
  README.md, architecture.md
  guides/ (project_brief, quick_setup, startup_guide_zh, startup_okx_dashscope, rag_agent_product)
  integration/ (okx_ip_whitelist_guide)
scripts/
  dev_up.py, run_api.py, seed_* , test_*
web/
  README.md, app/, components/, lib/
```

## 快速开始
### 1. 环境准备
```bash
poetry install
cp .env.example .env   # 配置数据库、AI、券商密钥
cd web && npm install
```

### 2. 启动服务
- **推荐**：`poetry run python scripts/dev_up.py`
  - docker 启动 Postgres → 初始化数据表、示例账户/交易/AI 日志 → FastAPI 监听 `http://localhost:8080`，Next.js 监听 `http://localhost:3000`
- **手动模式**：
  1. `poetry run python scripts/bootstrap_db.py`
  2. `poetry run python scripts/seed_sample_trades.py && scripts/seed_sample_ai_logs.py`
  3. `poetry run python scripts/run_api.py`
  4. `cd web && npm run dev`

### 3. 联调验证
```bash
curl http://localhost:8080/healthz
curl http://localhost:8080/metrics/leaderboard
curl http://localhost:8080/ai/logs?limit=5
```
打开 `http://localhost:3000` 查看 LIVE 仪表盘；如需跨域，在 `web/.env.local` 中设定 `NEXT_PUBLIC_API_BASE=http://localhost:8080`。

## 文档索引
| 路径 | 内容 | 说明 |
|------|------|------|
| `docs/README.md` | 文档导航 | 阅读顺序与场景指引 |
| `docs/architecture.md` | 架构与演进 | 八层拆解、事件流、Roadmap |
| `docs/guides/project_brief.md` | 愿景/对标 | Alpha Arena 分析、能力清单 |
| `docs/guides/quick_setup.md` | 快速上手 | 5 分钟环境部署、常见故障排查 |
| `docs/guides/startup_guide_zh.md` | 深度指南 | API、数据库、脚本协作细节 |
| `docs/guides/startup_okx_dashscope.md` | 实操案例 | OKX + DashScope 接入流程 |
| `docs/guides/rag_agent_product.md` | 产品延伸 | RAG + Agent 场景与合规提示 |
| `docs/integration/okx_ip_whitelist_guide.md` | 集成 | OKX IP 白名单/外网访问配置 |

## 常用脚本
| Script | 作用 |
|--------|------|
| `scripts/dev_up.py` | 一键启动 docker + FastAPI + Next.js |
| `scripts/run_api.py` | 单独运行 FastAPI（支持 `--host` / `--port`） |
| `scripts/bootstrap_db.py` | 创建数据库及所有表 |
| `scripts/seed_sample_*.py` | 写入示例账户 / 交易 / AI 日志 |
| `scripts/test_ccxt_connection.py` | 验证 CCXT 交易所连通性 |

## 路线图
1. **真实券商接入**：完善 Alpaca、IBKR、Binance、OKX 等异步回报、对账与风控策略。
2. **AI 交易员增强**：更多 persona、RAG 工具、模型评估/回放、合规模块。
3. **工程化**：pytest + ruff + mypy + GitHub Actions，容器化部署模版。
4. **可观测性**：Prometheus/Grafana、Webhook 报警、事件回放工具。

欢迎通过 Issue / PR 反馈或贡献，Fork 后亦可参考 `docs/guides/*` 快速定制自己的 AI 交易场景。
