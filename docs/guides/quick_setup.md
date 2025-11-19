# AIAutoDeal 快速配置指南

## 🚀 5 分钟快速启动

### 零配置一键启动

如果希望快速体验前后端联动，可运行：

```bash
poetry run python scripts/dev_up.py
# 或 ./scripts/dev_up.sh / ./scripts/dev_up.ps1
```

脚本会启动 Postgres（docker compose）、初始化数据（含示例交易和 AI 日志），并分别开启 FastAPI 与 Next.js 开发服务器。

### 第一步：配置环境变量

复制并编辑 `.env` 文件：

```bash
cp .env.example .env
```

在 `.env` 中填入以下关键配置：

```bash
# ============ AI 模型配置（DashScope 兼容 OpenAI 接口） ============
AI_MODEL_PROVIDER=newapi
AI_NEWAPI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
AI_NEWAPI_API_KEY=你的百炼API_KEY
# 全局默认模型（DeepSeek 交易员）：deepseek-v3.2-exp
AI_MODEL_NAME=deepseek-v3.2-exp
# Qwen 交易员会在运行时覆盖为 qwen3-max，如需自定义可在 .env 中添加 AI_TRADER_QWEN_MODEL
AI_MAX_TOKENS=900
AI_TEMPERATURE=0.2

# ============ 券商配置 ============
BROKER_TYPE=alpaca                          # 推荐从 alpaca 模拟盘开始

# Alpaca 模拟盘（免费）
BROKER_ALPACA_BASE_URL=https://paper-api.alpaca.markets
BROKER_ALPACA_API_KEY=你的API_KEY          # 从 https://app.alpaca.markets/paper/dashboard 获取
BROKER_ALPACA_SECRET_KEY=你的SECRET_KEY

# ============ 行情数据 ============
MARKET_POLYGON_API_KEY=你的密钥             # 从 https://polygon.io 获取（可选，用于实时行情）

# ============ 数据库（默认即可）============
DATABASE_SYNC_DSN=postgresql+psycopg://aiautodeal:aiautodeal@localhost:5432/aiautodeal
DATABASE_ASYNC_DSN=postgresql+asyncpg://aiautodeal:aiautodeal@localhost:5432/aiautodeal
```

---

### 第二步：安装依赖

```bash
# 基础依赖
poetry install

# AI 相关依赖
poetry add openai anthropic tenacity

# 额外券商支持（可选）
poetry add ib_insync python-binance

# 定时任务
poetry add apscheduler
```

---

### 第三步：启动基础设施

```bash
# 使用 Docker 启动数据库和 Kafka
docker-compose up -d postgres kafka zookeeper

# 等待服务启动（约 10 秒）
sleep 10

# 初始化数据库
poetry run python -m scripts.bootstrap_db
```

---

### 第四步：测试 AI 连接

创建测试脚本 `test_ai.py`：

```python
import asyncio
from aiautodeal.adapters.ai import get_ai_client, MarketContext

async def test():
    client = get_ai_client()

    context = MarketContext(
        symbol="AAPL",
        current_price=178.50,
        features={"ma_20": 175.3, "rsi": 58.5}
    )

    decision = await client.generate_trading_signal(context)
    print(f"AI 决策: {decision.action} {decision.quantity} 股")
    print(f"置信度: {decision.confidence:.0%}")
    print(f"理由: {decision.reasoning}")

asyncio.run(test())
```

运行测试：

```bash
poetry run python test_ai.py
```

预期输出：
```
AI 决策: buy 10.0 股
置信度: 75%
理由: 短期均线突破长期均线，RSI 显示未超买...
```

---

### 第五步：测试券商连接

```bash
poetry run python -c "
import asyncio
from aiautodeal.adapters.broker.alpaca import AlpacaClient

async def test():
    client = AlpacaClient()
    account = await client.get_account(None)
    print(f'账户权益: \${account[\"equity\"]}')
    print(f'购买力: \${account[\"buying_power\"]}')
    await client.close()

asyncio.run(test())
"
```

---

### 第六步：运行完整交易测试

```bash
poetry run python scripts/run_ai_auto_trading.py
```

成功输出示例：
```
INFO - Starting AI auto-trading for AAPL
INFO - AI Decision: buy @ confidence 78%
INFO - Risk check PASSED
INFO - Order executed: FILLED - Filled 10 @ 178.55
```

---

## 📋 获取 API 密钥的详细步骤

### OpenAI API Key

1. 访问 https://platform.openai.com/signup
2. 注册/登录账户
3. 点击右上角头像 → "View API keys"
4. 点击 "Create new secret key"
5. 复制密钥（格式：`sk-proj-...`）
6. 粘贴到 `.env` 的 `AI_OPENAI_API_KEY`

**费用**：按使用量计费，GPT-4o 约 $2.50/百万 token（输入）

### Anthropic API Key

1. 访问 https://console.anthropic.com/
2. 注册/登录
3. Settings → API Keys → Create Key
4. 复制密钥（格式：`sk-ant-...`）

**费用**：Claude 3.5 Sonnet 约 $3/百万 token（输入）

### Alpaca 模拟盘密钥（推荐新手）

1. 访问 https://alpaca.markets/
2. 注册账户（无需入金）
3. 登录后选择 "Paper Trading"
4. 进入 Dashboard → "Your API Keys"
5. 点击 "Generate New Keys"
6. 勾选 "Paper Trading"
7. 复制 API Key 和 Secret Key

**费用**：完全免费，模拟 10 万美金账户

### Polygon.io 行情数据（可选）

1. 访问 https://polygon.io/
2. 注册免费套餐（Starter Plan）
3. Dashboard → API Keys
4. 复制密钥

**费用**：免费版限 5 次/分钟，付费版 $29/月起

---

## 🔍 故障排查

### 问题 1：数据库连接失败

**错误**：`could not connect to server: Connection refused`

**解决**：
```bash
# 检查 Docker 是否启动
docker ps | grep postgres

# 如果没有，启动容器
docker-compose up -d postgres

# 测试连接
docker exec -it aiautodeal-postgres-1 psql -U aiautodeal -d aiautodeal
```

### 问题 2：AI API 返回 401 Unauthorized

**原因**：API Key 无效或未配置

**解决**：
1. 检查 `.env` 文件中的密钥是否正确
2. 确认密钥格式（OpenAI: `sk-proj-...`, Anthropic: `sk-ant-...`）
3. 重启应用以加载新环境变量

### 问题 3：Alpaca API 报错 "forbidden"

**原因**：使用了实盘 API 地址但账户未入金

**解决**：
```bash
# 确认使用模拟盘地址
BROKER_ALPACA_BASE_URL=https://paper-api.alpaca.markets
```

### 问题 4：缺少依赖包

**错误**：`ModuleNotFoundError: No module named 'openai'`

**解决**：
```bash
poetry add openai anthropic tenacity
```

---

## 🎯 推荐的学习路径

### 第 1 周：熟悉基础
- [ ] 完成上述 6 步配置
- [ ] 理解 AI 决策 → 风控 → 执行的流程
- [ ] 在模拟盘手动触发 10 笔交易
- [ ] 阅读 `docs/architecture.md`

### 第 2 周：策略开发
- [ ] 修改 `aiautodeal/strategy/runtime.py` 添加自定义指标
- [ ] 调整 AI prompt 改变决策风格
- [ ] 实现多标的轮询交易
- [ ] 添加邮件/Telegram 通知

### 第 3 周：风控优化
- [ ] 调整 `.env` 中的 `RISK_*` 参数
- [ ] 实现止损/止盈逻辑
- [ ] 添加每日最大交易次数限制
- [ ] 记录和分析历史决策

### 第 4 周：自动化部署
- [ ] 使用 `apscheduler` 实现定时交易
- [ ] 部署到云服务器（AWS/阿里云）
- [ ] 配置监控告警（Prometheus + Grafana）
- [ ] 准备实盘前的完整测试

---

## 💡 常见配置场景

### 场景 1：保守型策略（低频交易）

```bash
# .env 配置
AI_TEMPERATURE=0.3              # 降低随机性
RISK_MAX_LEVERAGE=1.2           # 限制杠杆
RISK_MAX_SINGLE_POSITION_PCT=0.1  # 单仓位不超过 10%
```

### 场景 2：激进型策略（高频交易）

```bash
AI_TEMPERATURE=0.8
RISK_MAX_LEVERAGE=2.5
RISK_MAX_SINGLE_POSITION_PCT=0.3
```

### 场景 3：加密货币交易

```bash
BROKER_TYPE=binance
BROKER_BINANCE_API_KEY=你的密钥
BROKER_BINANCE_SECRET_KEY=你的密钥

# 修改 run_ai_auto_trading.py 中的 SYMBOL
SYMBOL = "BTCUSDT"  # 比特币兑 USDT
```

---

## 📞 获取帮助

- **文档**：查看 `docs/api_integration_guide.md` 获取完整接入指南
- **示例代码**：参考 `scripts/` 目录下的脚本
- **常见问题**：阅读 `README.md` 的 FAQ 部分
- **社区支持**：加入项目 Discussion 或提 Issue

---

## ⚠️ 上线前检查清单

在切换到实盘交易前，务必确认：

- [ ] 模拟盘运行至少 30 天无重大错误
- [ ] 累计盈利 > 5%（模拟盘）
- [ ] 最大回撤 < 10%
- [ ] 所有风控规则已测试
- [ ] 紧急停止机制已实现
- [ ] 资金量 < 总资产的 5%（初期）
- [ ] 已购买交易所 API 保险（如适用）
- [ ] 已咨询财务/法律顾问

---

**祝交易顺利！记住：先用模拟盘练习，切勿盲目入市。**
