# 智能客服中台

LangGraph 多智能体客服：规则前置 → 结构化路由 → 领域 Agent（知识 / 订单 / 物流 / 售后）→ MCP 风格工具层。资金与履约动作在提交前挂起转人工，人工批准后从断点恢复执行，驳回则回滚，全程审计留痕。

## 架构

```
FastAPI 接入层（SSE / 静态页 / 审批 API）
        ↓
LangGraph 编排层：prefilter → route → clarify | agent → approval → respond
        ↓
领域 Agent：knowledge / order / logistics / after_sale（结构化卡片）
        ↓
工具与数据层：工具注册器（Schema 校验 + 错误分类 + 调用计时）+ 仓储 / 知识索引 / 记忆 / 审批
```

- **意图枚举**：`knowledge`、`order`、`logistics`、`after_sale`、`human_transfer`，外加 `clarify` 澄清分支。
- **路由**：`StubLLM` 默认按关键字规则给出 Pydantic 结构化决策；真实 provider 走 OpenAI 兼容接口。解析失败修复重试一次，仍失败转澄清。
- **指代与补全**：路由判不出意图时，按上文意图与已收集槽位补全；「它现在怎么样了」会还原成带订单号的查询。
- **卡片**：订单卡片、物流轨迹、售后结论各有 Pydantic 模型，校验失败降级纯文本并记录错误。
- **HITL**：退款 / 补发 / 赔付一律先建审批单并 `interrupt`，状态机 `pending → approved → executed`、`pending → rejected → rolled_back`、`pending → cancelled`，每次迁移写审计记录。
- **记忆**：短期 10 轮窗口（Redis 兜底内存 LRU），每 10 轮摘要压缩，闲置 5 分钟归档到长期记忆（PostgreSQL 兜底 SQLite）。见 [docs/memory-demo.md](docs/memory-demo.md)。
- **可观测性**：路由决策、LLM 调用（次数/耗时）、工具调用（名称/参数/结果/耗时）、审批触发与状态迁移、拒答、流式分片均落结构化日志并计入内存指标，`/metrics` 可查。

## 目录

```
app/api/            接入层：chat(SSE) / approvals / pages
app/orchestration/  LangGraph 图与节点
app/routing/        规则前置、结构化路由、槽位、指代消解
app/agents/         四个领域 Agent
app/tools/          工具注册器与各领域工具
app/repositories/   订单 / 物流 / 知识 / 售后 / 审批仓储
app/memory/         短期、长期与记忆服务
app/approvals/      审批服务与受控模拟执行器
app/observability/  内存指标
app/web/            客服聊天页与人工审批台
eval/               20 条评测场景与执行脚本
tests/              pytest 用例（唯一 seam：create_app + TestClient）
docs/               决策记录、规格、issue tracker 约定、记忆演示步骤
```

## 本地启动

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8010
```

- 客服聊天页：<http://127.0.0.1:8010/>（SSE 逐字渲染、卡片、引用、会话复用）
- 人工审批台：<http://127.0.0.1:8010/human>（3 秒轮询待处理审批单）
- 健康检查：<http://127.0.0.1:8010/health>（含 LLM 与记忆后端）
- 内存指标：<http://127.0.0.1:8010/metrics>

## 测试与评测

```bash
python -m pytest tests -q
python -m eval.run_eval
```

评测脚本覆盖 20 条场景：五类意图路由、缺参追问、指代消解、知识拒答、高危转人工、HITL 中断-批准-驳回-取消。全部场景走同一 HTTP seam（`TestClient(create_app())`），输出通过率、失败原因、节点轨迹与耗时；stub 模式下通过率 100%，未达标时脚本以非零码退出。

## API 契约

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/chat` | 聊天入口，SSE 事件：`handoff` / `approval` / `card` / `citation` / `token` / `done` |
| GET | `/api/sessions/{id}` | 会话历史、摘要、当前意图、槽位与待审批单 |
| GET | `/api/approvals?status=pending` | 审批单列表 |
| GET | `/api/approvals/{id}` | 审批单详情与完整状态迁移 |
| POST | `/api/approvals/{id}/approve` | 批准并 resume 图执行，落到 `executed` |
| POST | `/api/approvals/{id}/reject` | 驳回并回滚业务状态，落到 `rolled_back` |
| POST | `/api/approvals/{id}/cancel` | 用户取消，落到 `cancelled` |
| GET | `/health` / `/metrics` | 依赖可用性与内存指标 |

`done` 事件载荷包含 `intent`、`resolved_query`、`slots`、`missing_slots`、`routed_to`、`citations`、`pending_approval`、`errors`，便于评测与复盘。

## 配置

全部从环境变量读取，见 [.env.example](.env.example)。默认值即为可直接运行的本地模式：stub LLM、内存仓储、内存短期记忆、SQLite 长期记忆、本地向量检索。

## 未验证项

以下内容已交付代码或配置，但本次**未实际验证**，不得视为已支持：

- **Docker 编排**：`Dockerfile` 与 `docker-compose.yml` 已提供，容器内构建与启动未验证。
- **真实 Redis**：`RedisShortTermMemory` 与自动退化逻辑已实现，未连接真实 Redis 验证。
- **真实 PostgreSQL**：`PostgresLongTermMemory` 已实现，未连接真实 PostgreSQL 验证。
- **Milvus + BGE-M3**：知识检索目前只有本地兜底实现（哈希 n-gram 向量 + 词覆盖率融合），Milvus 适配未实现、未验证。
- **真实模型 token 级流式**：`OpenAICompatLLM` 已实现流式接口，但当前 SSE 仍是图执行后按分片推送 `token` 事件，未验证真实模型的逐 token 流式输出。
- **前端交互**：两个页面只验证了 HTTP 契约与页面要素，本机浏览器自动化不可用，未做真实浏览器交互回归。

## 安全

- 模型 Key、GitHub 凭据等敏感信息只从环境变量读取，仓库内只保留 `.env.example`。
- 审批、工具调用、路由决策均留日志与指标，便于事后复盘。
