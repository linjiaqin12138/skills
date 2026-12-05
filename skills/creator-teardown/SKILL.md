---
name: creator-teardown
description: 拆解一个小红书、B站、抖音或视频号博主：抓主页作品，找出高赞高流量，编码封面与选题，算出数据，产出 insights.md 和 answer-me-with-html 报告。用户给博主主页链接、说「拆解这个号」「分析流量密码」「找他的爆款」时使用。
---

# creator-teardown

目标是回答一个问题：**这个号靠什么拿流量，哪几条动作可以搬走。**

产物是一套可复用的目录，后面的 content-recipe 直接读它：

```tree
creators/<平台>-<账号>/
  profile.json     账号信息与数据缺口
  notes.json       每条作品：标题/点赞/收藏/评论/时间/封面
  covers/          封面原图
  sheet.jpg        带序号和点赞的封面拼图
  stats.json       所有算出来的数
  insights.md      结论，给 content-recipe 用
  report.draft.md  am 草稿，补全后渲染
  report.html      最终报告
```

## 0 先确认输入

缺了先问，不要猜：

- 主页链接（小红书要带 `xsec_token`，过期就让用户重新复制）
- 平台
- 要拆几条（默认最近 30 条，最多 50）
- Top N（默认 10）
- 输出目录（默认 `creators/<平台>-<账号>/`）

## 1 取数

下面命令里的 `<skill-dir>` 指本 SKILL.md 所在目录。产物路径相对当前项目。

小红书：

```bash
python3 <skill-dir>/scripts/fetch_xhs.py "<主页链接>" -o creators/xhs-<uid>
```

B站：

```bash
python3 <skill-dir>/scripts/fetch_bili.py "https://space.bilibili.com/<mid>" -o creators/bili-<mid>
```

抖音、视频号没有稳定公开接口。按 `references/platforms.md` 的手动流程，让用户导出或截图，再把数据写成 `notes.json`。不要为了凑数编造点赞。

小红书常见的失败：

- 跳到 `website-login` 或 `captcha`：链接过期或请求过快。停 10 分钟，换新链接。
- `note id` 为空：未登录访客拿不到单条笔记，收藏和评论也就拿不到。报告里必须写明。
- 封面下载失败：少了 Referer 或被限流。等一会重跑，不要并发。

## 2 算数与拼图

```bash
python3 <skill-dir>/scripts/analyze.py creators/xhs-<uid> --top 10
```

它会写 `stats.json`、`sheet.jpg`、`insights.md`、`report.draft.md`。数字只信 `stats.json`。

## 3 看封面，做主题编码

必须真的看 `sheet.jpg`（用 ReadMediaFile），不要只读标题。逐条给 2–4 个标签：

- 场景：小卖部、教室、街头、家里、户外
- 人物：双人组、单人、真人出镜、无人
- 道具：具体品牌或物件
- 情绪：怀旧、搞笑、治愈、冲突、告别

把标签写进 `notes.json` 的 `tags` 字段，再按标签聚合，算每个母题的条均。没有标签的聚合不算结论。

## 4 写结论

先改 `insights.md`，再改 `report.draft.md`。结论必须满足：

- 每条结论后面跟数字，例如「时间锚点类 5 条，均值 185，是账号均值的 1.4 倍」。
- 区分**平台给的数**和**你的判断**。判断写成「推测」，并给出验证方法。
- 至少一条反例：什么做法数据最差。
- 「不能迁移」写清平台红利、账号人设、资源门槛。

## 5 渲染报告

用 answer-me-with-html 技能的 am CLI。先补全 `report.draft.md` 里所有「待补」，再渲染：

```bash
node <answer-me-with-html>/scripts/am.mjs render creators/xhs-<uid>/report.draft.md \
  -o creators/xhs-<uid>/report.html
```

报告固定 8 块：结论、Top N、走势、母题、标题、视觉、节奏、反例与复用。每块只回答一个问题。

渲染前检查：

- 榜单数字与 `stats.json` 一致
- 图表按时间升序，不是按点赞降序
- 封面图用绝对路径
- 数据缺口写在报告里，不藏在脚注

## 6 交付

回复只给 3 行：一句核心公式、一句数据口径、页面链接。完整表格留在页面里。

如果用户接下来要做内容，提示他跑 content-recipe，并告诉他 `insights.md` 的路径。

## 硬规则

- 不编造点赞、收藏、评论、发布时间。
- 不把「点赞高」直接说成「内容好」，先看它是不是平台推荐或蹭热点。
- 单个账号样本小，结论写成「这个号的规律」，不要写成「平台规律」。
- 一个账号一次最多 60 个请求。被风控就停，不要换 IP 硬刷。
