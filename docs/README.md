# AIAutoDeal 文档索引

这里汇总了所有仍在维护的文档，并按“架构 / 指南 / 集成”拆分，方便快速定位。

## 📁 目录结构

| 路径 | 类型 | 说明 |
|------|------|------|
| [architecture.md](architecture.md) | 架构说明 | 服务拆分、事件流、数据存储及扩展规划 |
| [PROGRESS.md](PROGRESS.md) | 版本动态 | 最近一次里程碑/打通情况摘要 |
| [guides/project_brief.md](guides/project_brief.md) | 愿景&竞品 | Alpha Arena 对标分析、整体能力清单 |
| [guides/quick_setup.md](guides/quick_setup.md) | 快速入门 | 5 分钟完成环境准备与本地联调 |
| [guides/startup_guide_zh.md](guides/startup_guide_zh.md) | 深度指南 | 逐步讲解 API、数据库、脚本的协同方式 |
| [guides/startup_okx_dashscope.md](guides/startup_okx_dashscope.md) | AI&券商配置 | 以 OKX + DashScope 为例的实操流程 |
| [guides/rag_agent_product.md](guides/rag_agent_product.md) | 产品延展 | RAG + Agent 场景、合规管控与演进建议 |
| [integration/okx_ip_whitelist_guide.md](integration/okx_ip_whitelist_guide.md) | 集成参考 | OKX IP 白名单与外网访问配置 |

> 其他历史文档若暂未迁移，可按需放入 `docs/archive/`，确保主目录保持聚焦。

## 🚀 推荐阅读顺序

1. **初次接触**：`guides/project_brief.md` → `architecture.md` → `PROGRESS.md`
2. **本地跑通**：`guides/quick_setup.md` → `guides/startup_guide_zh.md`
3. **对接真实券商/模型**：`guides/startup_okx_dashscope.md` + `integration/okx_ip_whitelist_guide.md`
4. **探索 RAG/Agent 能力**：`guides/rag_agent_product.md`

## 🧭 常见场景

- **我要演示 Demo**：按 `guides/quick_setup.md` 执行，确保数据库 + FastAPI + Next.js 同时启动。
- **需要扩展交易接入**：阅读 `guides/startup_okx_dashscope.md` 并检查 `aiautodeal/adapters/broker/*` 的示例实现。
- **编写业务汇报**：可直接引用 `guides/project_brief.md` 与 `PROGRESS.md`，里面包含背景、对标与里程碑。

如需新增文档，请优先放入 `guides/` 或 `integration/` 并在本索引补充行，保持目录清晰。
