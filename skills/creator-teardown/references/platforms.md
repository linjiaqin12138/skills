# 各平台取数

目标是把每个平台的数据落成同一份 `profile.json` 和 `notes.json`。字段不齐就留 `null`，不要填 0。

## 小红书

主页链接形如：

```text
https://www.xiaohongshu.com/user/profile/<user_id>?xsec_token=...&xsec_source=pc_feed
```

页面里的 `window.__INITIAL_STATE__` 直接带作品列表，`scripts/fetch_xhs.py` 已经处理好。

拿不到的东西：

- `noteId` 对未登录访客为空。没有 id 就打不开单条笔记。
- 收藏、评论、转发数只在笔记详情页，未登录也拿不到。
- 老链接的 `xsec_token` 会过期，表现为 302 到登录页或验证码。

处理：报告里把「收藏/评论不可得」写进数据口径，榜单按点赞排。用户能提供登录态时，再逐条补。

## B站

`scripts/fetch_bili.py` 用这两个公开接口：

```text
https://api.bilibili.com/x/space/arc/search?mid=<mid>&ps=50&pn=1&order=pubdate
https://api.bilibili.com/x/web-interface/view?bvid=<bvid>
```

列表接口有播放、弹幕、评论、收藏、时长；点赞要逐条查 view 接口，默认不查，避免风控。

常见返回：

- `-799`：请求过于频繁。停 10–30 分钟。
- `-352`：wbi 风控。带上浏览器 cookie，或改为手动导出。
- `412`：缺 UA 或 Referer。

## 抖音

没有稳定公开列表接口。按下面顺序取：

1. 让用户打开创作者中心，导出作品数据（Excel 或 CSV）。
2. 用户给单条分享链接时，用 `video-downloader` 技能下载，再逐条记录。
3. 都没有时，让用户发主页截图，人工录入标题、点赞、发布时间。

不要用第三方付费接口，也不要伪造 `sec_uid`。

## 视频号

只能在微信里看，没有公开列表。让用户发主页截图或逐条转发，人工录入。字段允许缺失。

## 统一格式

`profile.json`：

```json
{
  "platform": "xiaohongshu",
  "handle": "账号名",
  "user_id": "5dc159f0000000000100b482",
  "red_id": "Gyuanl118",
  "bio": "简介原文",
  "location": "山东",
  "followers": "10+",
  "likes_collects": "1千+",
  "posted_count": 18,
  "logged_in": false,
  "captured_at": "2026-12-05T13:00:00+08:00",
  "source_url": "原始链接",
  "data_quality": ["未登录页面：收藏与评论数不可得"]
}
```

`notes.json`：

```json
[
  {
    "id": "6a7c60c30000000022017582",
    "title": "标题原文",
    "type": "video",
    "likes": 371,
    "views": null,
    "collects": null,
    "comments": null,
    "shares": null,
    "duration_s": 24,
    "published_at": "2026-11-21T11:21:00+08:00",
    "cover": "covers/01.jpg",
    "url": "https://www.xiaohongshu.com/explore/<id>",
    "tags": ["小卖部", "双猫", "怀旧"]
  }
]
```

规则：

- 时间用 ISO 8601，带时区。
- `likes` 与 `views` 至少有一个，否则这条不进榜单。
- `tags` 由第 3 步人工补，不用脚本猜。
- 缺的字段写 `null`，并在 `data_quality` 里说明原因。
