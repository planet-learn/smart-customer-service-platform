# 记忆模块手工验证（demo 交付）

记忆模块按决策 #9 以 demo 交付：短期窗口、摘要压缩、闲置结束、长期归档，不纳入自动化测试。
以下步骤在本机无 Redis / PostgreSQL 时全部走本地兜底，可直接执行。

## 1. 启动服务

```bash
python -m uvicorn app.main:app --port 8000
curl http://127.0.0.1:8000/health
```

`/health` 的 `dependencies.memory` 会显示当前后端：缺省为 `short_term=in-memory`、`long_term=sqlite`。

## 2. 验证滑动窗口与摘要压缩

```bash
for i in $(seq 1 10); do
  curl -s -X POST http://127.0.0.1:8000/api/chat \
    -H "Content-Type: application/json" \
    -d "{\"session_id\":\"demo-1\",\"user_id\":\"u-demo\",\"message\":\"第 ${i} 轮：退款多久到账\"}" > /dev/null
done
```

- 每轮结束后，短期记忆只保留最近 10 轮（20 条消息），更早的原文被裁剪。
- 第 10 轮会触发一次摘要压缩，摘要随下一轮路由提示词进入上下文（`summary` 字段）。

## 3. 验证闲置结束与长期归档

- 等待 5 分钟不发起新消息，后台清理任务（默认每 30 秒扫描一次）会结束该会话。
- 会话结束时摘要与用户偏好写入 `var/memory.sqlite3`，随后短期记忆被释放。

```bash
python - <<'PY'
import sqlite3
print(sqlite3.connect("var/memory.sqlite3").execute(
    "SELECT session_id, user_id, summary, preferences, closed_at FROM session_summaries"
).fetchall())
PY
```

## 4. 验证后端退化

- 配置 `REDIS_URL` 但 Redis 未启动：日志出现 `redis_unavailable_fallback_in_memory`，服务照常提供对话。
- 配置 `POSTGRES_DSN` 但 PostgreSQL 未启动：日志出现 `postgres_unavailable_fallback_sqlite`，归档写入 SQLite。

## 参数

| 环境变量 | 默认值 | 含义 |
| --- | --- | --- |
| `MEMORY_WINDOW_TURNS` | 10 | 短期窗口保留轮数 |
| `MEMORY_SUMMARY_EVERY_TURNS` | 10 | 每多少轮触发一次摘要压缩 |
| `MEMORY_IDLE_SECONDS` | 300 | 会话闲置多久自动结束 |
| `MEMORY_SWEEP_INTERVAL_SECONDS` | 30 | 清理任务扫描间隔 |
| `MEMORY_DB_PATH` | `var/memory.sqlite3` | 长期记忆 SQLite 路径 |
| `REDIS_URL` | 空 | 配置后尝试接入 Redis |
| `POSTGRES_DSN` | 空 | 配置后尝试接入 PostgreSQL |
