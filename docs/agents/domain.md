# 领域文档

布局：single-context（单一边界上下文）。

- `GLOSSARY.md`：领域术语表，位于仓库根目录
- `docs/adr/`：架构决策记录
- `docs/decisions.md`：本轮需求澄清锁定的决策清单

使用规则：

- 写 spec、ticket、代码注释与测试名时使用 `GLOSSARY.md` 中的术语
- 触及某区域的改动前，先读该区域相关 ADR
- 术语不一致时以 `GLOSSARY.md` 为准，先改术语再加功能
