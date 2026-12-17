# 智能客服中台

LangGraph 多智能体客服：规则前置 → 结构化路由 → 领域 Agent（知识 / 订单 / 物流 / 售后）→ 工具层，资金与履约动作在提交前挂起转人工，审批通过后从断点恢复执行。

## 本地启动

```bash
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8010
```

- 客服聊天页：<http://127.0.0.1:8010/>
- 人工审批台：<http://127.0.0.1:8010/human>
- 健康检查：<http://127.0.0.1:8010/health>

## 测试与评测

```bash
python -m pytest tests -q
python -m eval.run_eval
```

评测脚本覆盖 20 条场景（五类意图路由、缺参追问、指代消解、知识拒答、高危转人工、HITL 中断-批准-驳回），全部通过 HTTP seam 执行，输出通过率、失败原因、节点轨迹与耗时；stub 模式下通过率 100%，未达标时脚本以非零码退出。

## 未验证项

- Dockerfile / compose 已交付，但容器内启动未验证。
- 真实 Redis、PostgreSQL、Milvus 连接未验证，本地一律走内存 / SQLite / 本地向量兜底。
- 真实模型 provider 的 token 级流式未验证（当前 SSE 为图执行后分片推送）。
- 前端页面交互未在真实浏览器验证（本机浏览器自动化不可用），仅验证了 HTTP 契约与页面要素。
