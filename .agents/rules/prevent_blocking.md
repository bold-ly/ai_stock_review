---
trigger: glob
globs: "stock_api/*.py, stock_api/**/*.py"
description: stock_api 后端 Python 文件的事件循环与并发约束。
---

# 后端异步边界

修改协程时检查它调用的同步函数，尤其是行情 SDK、爬虫和批量计算。
涉及阻塞风险或排查超时时，按 [防阻塞 Skill](../skills/prevent-eventloop-blocking/SKILL.md) 核对底层超时和并发上限。
交付检查沿用 [根文档](../../AGENTS.md) 的门禁。
