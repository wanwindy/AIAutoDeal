# AIAutoDeal 启动项目说明（快速上手）

本指南帮助你在本地 10–20 分钟内完成环境搭建、API 启动、以及核心功能（开/平仓、获取多币种K线）验证。

## 1. 环境准备

- 操作系统：Linux / macOS / Windows 10+
- Python：3.11
- 包管理：Poetry（推荐）
- 数据库：PostgreSQL（可用 Docker 启动）
- 可选：Kafka（事件总线，开发环境默认关闭）、CCXT（加密交易所接入）

安装 Poetry（未安装时）：

```bash
pip install --user poetry
# 或参考官方文档 https://python-poetry.org/docs/
```

## 2. 克隆与依赖安装

```bash
git clone <your-repo-url> AIAutoDeal
cd AIAutoDeal

# 安装依赖
poetry install
```

可选：安装 CCXT 以启用加密交易所与K线功能：

```bash
poetry add ccxt
```

## 3. 配置环境变量

复制示例配置并按需修改：

```bash
cp .env.example .env
```

关键配置说明（节选）：

- 数据库（与 docker-compose.minimal.yml 匹配）
  - `DATABASE_SYNC_DSN=postgresql+psycopg://aiautodeal:aiautodeal@localhost:5432/aiautodeal`
  - `DATABASE_ASYNC_DSN=postgresql+asyncpg://aiautodeal:aiautodeal@localhost:5432/aiautodeal`
- 券商类型（默认安全的纸面模式）
  - `BROKER_TYPE=paper`（本地测试推荐）
  - 或选择：`binance` / `okx` / `bybit` / `gateio` / `huobi` / `ccxt_generic`（需配置对应 API Key）
- 交易所凭证（示例）
  - `BROKER_BINANCE_API_KEY=...`
  - `BROKER_BINANCE_SECRET_KEY=...`
  - `BROKER_BINANCE_TESTNET=True`（建议先用测试网）
- AI（让 AI 驱动交易/分析，选配）
  - `AI_NEWAPI_API_KEY=...`

## 4. 启动数据库（Docker）

快速启动仅数据库：

```bash
docker compose -f docker-compose.minimal.yml up -d
```

或启动包含 Kafka/工具的完整编排：

```bash
docker compose up -d
```

## 5. 初始化数据库

### 5.1 启动PostgreSQL数据库

如果使用Docker启动PostgreSQL：

```bash
docker compose -f docker-compose.minimal.yml up -d postgres
```

或者检查本地是否已安装PostgreSQL：

```bash
# 检查PostgreSQL是否运行
psql --version

# 如果未运行，需要先启动PostgreSQL服务
# Windows: 使用 services.msc 启动 PostgreSQL
# Linux: sudo systemctl start postgresql
# macOS: brew services start postgresql
```

### 5.2 运行数据库初始化脚本

创建数据库与表：

```bash
poetry run python scripts/bootstrap_db.py
```

**注意：** 如果遇到SQLAlchemy参数化错误，脚本会自动修复。如果数据库已存在但表结构不正确，脚本会重建表。

### 5.3 验证数据库连接

检查数据库是否正常工作：

```bash
# 查看现有账户
curl http://localhost:8080/accounts/

# 应该返回类似以下内容：
# [{"id":"b3a972e7-7354-49be-b86a-22a7af1621ed","name":"paper_default","broker":"paper","buying_power":100000.0,"equity":100000.0,"is_live":false}]
```

**重要提示：** 系统会自动创建一个默认的`paper_default`账户，使用这个账户ID进行测试。

## 6. 启动 API 服务

```bash
poetry run python scripts/run_api.py --host 0.0.0.0 --port 8080
```

健康检查：

```bash
curl http://localhost:8080/healthz
```

## 6.1 完整启动流程示例

### Windows 环境（本地PostgreSQL）
```powershell
# 1. 检查PostgreSQL服务状态
Get-Service postgresql

# 2. 如果未运行，启动服务
Start-Service postgresql

# 3. 进入项目目录
cd E:\AIAutoDeal

# 4. 安装依赖（首次）
poetry install

# 5. 初始化数据库
poetry run python scripts/bootstrap_db.py

# 6. 启动API服务（在新终端）
poetry run python scripts/run_api.py --host 0.0.0.0 --port 8080

# 7. 在另一个终端测试
curl http://localhost:8080/healthz
curl http://localhost:8080/accounts/

# 8. 测试开仓
curl -X POST http://localhost:8080/intents/place_order `
  -H "Content-Type: application/json" `
  -d '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "LONG",
    "target_quantity": 1
  }'
```
Invoke-RestMethod -Uri "http://localhost:8080/intents/place_order" `
  -Method POST `
  -Headers @{ "Content-Type" = "application/json" } `
  -Body '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "LONG",
    "target_quantity": 1
  }'


### Linux/macOS 环境（Docker）
```bash
# 1. 启动PostgreSQL
docker compose -f docker-compose.minimal.yml up -d postgres

# 2. 等待数据库启动
sleep 10

# 3. 初始化数据库
poetry run python scripts/bootstrap_db.py

# 4. 启动API服务
poetry run python scripts/run_api.py --host 0.0.0.0 --port 8080 &

# 5. 测试服务
curl http://localhost:8080/healthz
curl http://localhost:8080/accounts/

# 6. 测试开仓
curl -X POST http://localhost:8080/intents/place_order \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "LONG",
    "target_quantity": 1
  }'
```

## 7. 核心功能验证

### 7.1 开仓/平仓（通过下单意图）

API 端点：`POST /intents/place_order`

**重要提示：** 使用系统自动创建的默认账户ID，而不是自定义ID。

#### 7.1.1 获取可用账户ID

首先查看现有账户：

```bash
curl http://localhost:8080/accounts/
```

示例返回：
```json
[
  {
    "id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "name": "paper_default",
    "broker": "paper",
    "buying_power": 100000.0,
    "equity": 100000.0,
    "is_live": false
  }
]
```

#### 7.1.2 开仓示例（使用实际账户ID）

开多 1 单位，使用默认的`paper_default`账户：

```bash
curl -X POST http://localhost:8080/intents/place_order \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "LONG",
    "target_quantity": 1
  }'
```

```powershell
Invoke-WebRequest -Uri "http://localhost:8080/intents/place_order" `
  -Method POST `
  -Headers @{ "Content-Type" = "application/json" } `
  -Body '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "LONG",
    "target_quantity": 1
  }'
```

成功响应示例：
```json
{
  "intent_id": "a8f38b6e-9c62-41f4-9732-3763ac2b1b42",
  "status": "FILLED",
  "reason": "ACCEPTED"
}
```

开空/平多（方向 SHORT，数量为负可用于做空场景；在 paper/合约场景下可减仓/平仓）：

```bash
curl -X POST http://localhost:8080/intents/place_order \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "demo_model",
    "account_id": "b3a972e7-7354-49be-b86a-22a7af1621ed",
    "symbol": "AAPL",
    "direction": "SHORT",
    "target_quantity": -1
  }'
```

更全面的连通性与下单测试脚本（谨慎使用 `--real-order`）：

```bash
# 检查交易所功能、账户与持仓
poetry run python scripts/test_ccxt_connection.py --broker binance

# 提交真实订单（危险，先用测试网/小额）
poetry run python scripts/test_ccxt_connection.py --broker binance --real-order
```

### 7.2 获取多个币种的K线（供 AI 实时查看）

REST 多符号 K 线：`GET /market/ohlcv`

```bash
curl "http://localhost:8080/market/ohlcv?exchange=binance&symbols=BTC/USDT,ETH/USDT&timeframe=1m&limit=200"
```

终端流式打印（基于 CCXT 轮询，近实时）：

```bash
poetry run python scripts/stream_crypto_bars.py \
  --exchange binance \
  --symbols BTC/USDT,ETH/USDT \
  --timeframe 1m
```

进程内使用（策略/AI 直接订阅回调）：

```python
from aiautodeal.adapters.market.ccxt_feed import stream_ohlcv

async def on_bar(bar):
    # 将 bar 推给特征工程或 AI 模型
    ...

await stream_ohlcv(
    exchange_id="binance",
    symbols=["BTC/USDT", "ETH/USDT"],
    timeframe="1m",
    handler=on_bar,
)
```

### 7.3 AI 生成信号并自动下单（选配）

准备：在 `.env` 配置 `AI_NEWAPI_API_KEY`，并确保数据库中已有账户。

运行示例：

```bash
poetry run python scripts/ai_autotrade_crypto.py --symbol BTC/USDT --qty 0.001
```

脚本会：生成 AI 方向 → 风控评估 → 通过执行编排器下单（`BROKER_TYPE` 决定路由）。

## 8. 常见问题（FAQ）

1) `ccxt` 未安装或导入失败

- 解决：`poetry add ccxt`

2) 数据库连接失败

- 解决：确认 Docker 中 PostgreSQL 已启动；检查 `.env` 中 DSN 是否与容器端口一致（默认 5432）。
- 如果出现 "Database unavailable: OperationalError" 错误，运行：
  ```bash
  poetry run python scripts/bootstrap_db.py
  ```

3) "Account not found" 错误

- **原因：** 使用了不存在的账户ID
- **解决：** 首先查看可用账户列表：
  ```bash
  curl http://localhost:8080/accounts/
  ```
- 使用返回的账户ID（如`b3a972e7-7354-49be-b86a-22a7af1621ed`）进行操作，不要使用自定义的UUID。

4) 交易所下单报余额不足或签名错误

- 解决：优先使用测试网；检查 API Key、Secret、Passphrase（如 OKX 必需）；确认 `BROKER_*_TESTNET` 设置。

5) 如何"平仓"？

- 当前通过提交反向订单实现（例如持有多头则提交 `SHORT`/卖出相同数量）；如需严格 `reduceOnly`，可在 CCXT 适配器中扩展参数传递。

## 9. 安全与建议

- 开启测试网先验证 7+ 天；避免直接在实盘账户执行。
- API Key 最小权限：仅交易与读取，不要开启提现权限；绑定固定 IP。
- `.env` 切勿提交到 Git；使用密钥托管服务（Vault / AWS Secrets Manager 等）。

## 10. 关键文件速览

- API：`scripts/run_api.py`，路由：
  - 下单：`/intents/place_order`
  - K 线：`/market/ohlcv`
  - 健康检查：`/healthz`
- 交易所客户端：`aiautodeal/adapters/broker/*`（CCXT、Binance/OKX/Bybit等）
- 市场数据（加密K线）：`aiautodeal/adapters/market/ccxt_feed.py`
- 执行编排：`aiautodeal/execution/orchestrator.py`
- 风控引擎：`aiautodeal/risk/engine.py`
- 示例脚本：
  - `scripts/test_ccxt_connection.py`（交易所连通性）
  - `scripts/stream_crypto_bars.py`（多币K线流）
  - `scripts/ai_autotrade_crypto.py`（AI→风控→下单）

---

如需 WebSocket/SSE 推送K线或落地到 Kafka 供多方订阅，请联系维护者进行扩展（已预留 `EventBus` 与主题命名）。

