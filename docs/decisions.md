# 智能客服中台 · 需求决策记录

本文件是 `grilling` 三轮澄清后的锁定结论，是后续 spec / tickets / 实现的唯一决策来源。修改任何一条都必须先回到用户确认。

## 技术基线

1. 从零新建项目，不改造 `Desktop\项目` 下的其他客服仓库（它们没有 FastMCP 工具注册、`interrupt/resume` 审批链路、多层摘要记忆）。
2. 双模式：仓储、检索、缓存、记忆、LLM 全部走接口抽象。默认本地兜底实现可直接跑通；`.env` 切到 PostgreSQL / Milvus / Redis / OpenAI 兼容接口即为生产形态。
3. 交付范围：后端 + 最小前端（客服聊天页、人工审批工作台）+ 评测脚本。不做指标看板；Dockerfile 与 compose 会写但不纳入验收。
4. 工具层用 FastMCP 风格的注册器 + 参数 Schema 校验 + 进程内直调，不起独立 MCP server 进程；不引入 A2A 子 Agent 服务。
5. 验收门槛是硬指标：评测集 100% 通过、pytest 全绿、HITL 的三条路径各有集成测试。简历里的 92%/85%/首响降 80% 只作为目标写进文档，不作为验收条件（stub 模式下无法复现）。

## 业务规则

6. Issue tracker = GitHub Issues，仓库为 `planet-learn/smart-customer-service-platform`（私有，验收完成后可转公开）。
7. HITL：资金/履约类动作（退款、补发、赔付）无论金额一律挂起转人工；查询类、政策类不挂起。状态机 `pending → approved → executed`、`pending → rejected → rolled_back`、`pending → cancelled`，所有迁移写审计表，不设超时。
8. 短期记忆存 Redis，长期记忆存 PostgreSQL；本机无 Redis/PostgreSQL 时走内存与 SQLite 兜底实现。
9. 记忆参数：滑动窗口保留最近 10 轮；每满 10 轮触发一次摘要压缩；会话闲置超过 5 分钟自动结束，结束时压缩摘要写入长期记忆。记忆管理模块按 demo 交付，不纳入自动化测试。
10. 无模型 Key 时默认使用 stub LLM（确定性规则路由 + 模板回答）；真实 provider 走 OpenAI 兼容接口，按 `.env` 切换。pytest 与评测一律跑 stub。
11. Redis/PostgreSQL/Milvus 的真实连接本次不验收；README 必须单列"未验证项"，不得声称已跑通。

## 交付形态

12. 前端两个静态页：`/` 客服聊天（SSE 流式输出），`/human` 人工审批工作台（3 秒轮询）。
13. 评测集 20 条，覆盖五类意图路由、缺参追问、指代消解、知识拒答、高危转人工、HITL 中断-批准-驳回；stub 模式下通过率必须 100%。
14. 种子数据：10 个订单、6 条物流轨迹、3 个售后单、5 篇知识文档（退款政策、补发规则、物流时效、赔付标准、产品手册）。
15. 每个 ticket 一个 commit，全部完成后推送 `main` 到远程仓库；spec 与 tickets 以 GitHub Issues 发布并打 `ready-for-agent` 标签。

## 实现约束（从简历规格继承）

16. 四层：接入层（FastAPI + SSE）— 编排层（LangGraph Supervisor + 子图）— 领域 Agent 层（订单/物流/售后/知识）— 工具与数据层（MCP 风格工具 + 仓储）。
17. 意图枚举：`knowledge`（RAG）、`order`、`logistics`、`after_sale`、`human_transfer`，外加 `clarify` 澄清分支；指代消解与缺参补全由路由节点结构化输出。
18. 路由输出必须是 Pydantic 结构化对象：`intent`、`urgency`、`resolved_query`、`missing_slots`、`high_risk`、`reason`；解析失败走修复重试一次，仍失败则转澄清。
19. 领域 Agent 输出结构化卡片（订单卡片、物流轨迹、售后结论），校验通过才写入 State；异常输出纠错重试，保证下游字段稳定。
20. 知识问答基于检索结果回答并给出引用；检索分数低于阈值时明确拒答，禁止模型编造。
21. 高危关键词与情绪识别规则前置执行，命中直接进人工通道，不消耗 LLM 路由调用。
22. 售后 Agent 在提交资金动作前触发 `interrupt`，人工审批后 `resume` 恢复执行；驳回则回滚并留痕。
23. 会话状态 Schema 统一承载：消息、会话/用户标识、意图与紧急度、槽位、澄清轮次、卡片、引用来源、待审批单、错误与摘要。
24. LLM 调用、工具调用、审批触发、拒答必须可观测（日志 + 内存指标），便于评测复盘。
25. 安全：不在任何文件、日志、提交中保存模型 Key 或 GitHub 凭据；`.env` 只留 `.env.example`。

## 历史环境事实（2026-12-17 采集）

- Python 3.10.4；已装 fastapi / pydantic / uvicorn；未装 langgraph / langchain / fastmcp / redis / sqlalchemy / pymilvus。
- 本机无 Docker、无 Redis、无 PostgreSQL、无 psql/redis-cli、无 gh CLI。
- GitHub 连接器已授权账号 `planet-learn`；创建仓库返回 403（App 权限不足），授权已通过 RequestAuthorization 追加，需新会话生效。
- 用户曾在聊天中贴出 GitHub 密码：禁止使用、禁止落盘，已提示改密与开启 2FA。
