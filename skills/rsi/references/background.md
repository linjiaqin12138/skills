# 这套做法的来源

以下是 rsi 借鉴的公开工作，以及**有意没采用**的部分。写在这里是为了将来调整 skill 时知道每条设计来自哪里。

## 借鉴了什么

| 来源 | 核心做法 | rsi 里对应 |
|---|---|---|
| **Reflexion**（Shinn et al., 2023，[arXiv:2303.11366](https://arxiv.org/abs/2303.11366)） | 不更新权重，而是把尝试后的口头反思写进情景记忆，下一次尝试时带进上下文。HumanEval 上 pass@1 从 80% 到 91%。 | 整个"复盘 → 写下来 → 下次带上"的闭环；`**踩坑**` 字段就是反思文本 |
| **MemGPT / Letta memory blocks**（[docs.letta.com](https://docs.letta.com/guides/agents/memory-blocks)） | 记忆分成有标签、有描述、有大小上限的块，常驻上下文；agent 自己读写；说明字段决定 agent 会不会正确使用它。 | 记忆条目必须有"规则 + 场景关键词 + 次数 + 状态"的结构，而不是一段散文；索引段控制大小 |
| **Cline Memory Bank**（[docs.cline.bot](https://docs.cline.bot/prompting/cline-memory-bank)） | 用仓库里的 markdown 文件跨会话保持上下文；`activeContext.md` 更新最频繁，`progress.md` 记录进展；靠"update memory bank"触发。 | 用仓库内文件作为记忆载体（可 review、随代码走）；按"变化频率"分层：细则在记忆库，最近 5 条在 AGENTS.md |
| **Mem0**（Chhikara et al., 2025，[arXiv:2504.19413](https://arxiv.org/abs/2504.19413)） | 从对话里抽取要点后**去重、合并、更新**，而不是无限追加；显著降低 token 成本与延迟。 | `check` 查重、同标题合并计次、`--index` 原地改写 |
| **Agent Workflow Memory**（Wang et al., 2024，[arXiv:2409.07429](https://arxiv.org/abs/2409.07429)） | 把可复用的例程归纳成 workflow，再在下一次任务时按需注入。 | "反复出现的同类坑 → 升格为检查"；`次数` 字段就是归纳的触发信号 |
| **Letta MemFS / dreaming**（[docs.letta.com](https://docs.letta.com/concepts/memgpt)） | 记忆放在 git 追踪的文件系统里，由 agent"做梦"时整理。 | 记忆库放在仓库内、走 git：可 diff、可 review、可回滚 |

## 有意没采用的

- **向量检索 / 嵌入式记忆**：个人项目里"文件 + 标题 + 关键词"已经够召回，索引段就是召回入口。引入向量库会把"可 review"这个最值钱的属性丢掉。
- **让 agent 静默自改记忆**：写入必须先给用户看（`diff` 子命令），否则记忆库会积累错误经验并被下次当真。
- **无限增长的记忆**：每加一条就删/合并一条；`状态` 为"已工具化"的条目可以移出记忆库而只留检查本身的说明。
- **跨项目共享的全局记忆**：默认不写全局文件；跨项目经验必须经用户同意，以免一个项目的偏好污染另一个项目。

## 与本仓库 `layered-codebase` 的关系

`layered-codebase` 管**通用**分层规范；`rsi` 管**项目特有**经验。两者不互相复制：
通用规范改动写进 `layered-codebase`（库维护者的事），项目规则改动写进目标仓库的记忆库（rsi 的事）。
