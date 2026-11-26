# 视频下载 Skill 调研

> 调研日期：2026-11-26
> 需求：有哪些好用的「视频下载」类 Agent Skill，适合 Cursor / Claude Code，能按链接保存视频或提取音频
>
> 资料来源：GitHub 仓库 README、skills.sh / Awesome Skills / ClawHub 等索引页。**未逐一手动跑通下载**，稳定性与平台覆盖以项目自述为准。

## 背景

本仓库本地已安装的 skill（如 `make-video`、`manim-video`）偏「制作 / 讲解视频」，**没有现成的在线视频下载 skill**。调研时本机有 `ffmpeg`，未检测到 `yt-dlp`。

公开生态里，这类 skill 几乎都以 **yt-dlp** 为底层（少数叠加 **you-get** 做国内站回退），差异主要在：

1. 包装完整度（脚本、默认参数、错误提示）
2. 中文站与 Cookie / 隐私策略
3. 是否顺带转写、配音等下游能力
4. 安装方式是否适配 Cursor（`npx skills add … -a cursor`）

相关但不同需求：[`视频总结Skill调研.md`](./视频总结Skill调研.md)（下载只是中间步骤，目标是摘要）。

---

## 候选一览

### 1. feiskyer/video-skills → `download-video`（综合首选）

- 仓库：https://github.com/feiskyer/video-skills
- 定位：视频工作流套件——`download-video` / `transcribe-video` / `narrate-video`
- 安装热度：skills.sh 上套件总安装量约 600+（其中 download-video 约 170+，以索引页为准）
- 能力：YouTube、B 站、Twitter/X、TikTok 等 1000+ 站点；画质上限、仅音频 MP3、字幕、浏览器 Cookie；默认输出 `~/Downloads/Videos/`
- 亮点：
  - 中文触发词明确（「下载视频」「保存视频」「提取音频」）
  - 有平台踩坑文档（PO Token、B 站、TikTok 去水印等）
  - 可串成「下载 → 转写 → 笔记 / 配音」
- 依赖：`yt-dlp`、`ffmpeg`（转写 / 配音另有 Deno、TTS API 等）
- 安装：

```bash
npx skills add feiskyer/video-skills -a cursor
# 或 Claude Code：
# /plugin marketplace add feiskyer/video-skills
# /plugin install video-skills@video-skills
```

### 2. loyalyonggang/downloadAll（国内站 / 工程化更强）

- 仓库：https://github.com/loyalyonggang/downloadAll
- 定位：面向本地 AI Agent 的在线视频下载与媒体提取 Skill
- 能力：yt-dlp 覆盖主流站；额外适配**微信视频号**；支持画质限制、提 MP3、字幕、媒体信息查看
- 亮点：
  - 隐私优先：默认公开解析，需要 Cookie 时先说明并征得同意
  - 严格画质：指定 1080p 等不会静默升档
  - 下载后用 `ffprobe` 验时长 / 分辨率 / 大小
  - 防覆盖、播放列表误扩、任务加锁
  - 明确不绕过 DRM / 付费墙 / 地区限制
- 依赖：Node.js 22.20+、Python 3.10+、`yt-dlp`、`ffmpeg`、`ffprobe`
- 安装：

```bash
npx skills add loyalyonggang/downloadAll -g -a cursor
```

### 3. lwmxiaobei/yt-dlp-skill（轻量、装 Cursor 方便）

- 仓库：https://github.com/lwmxiaobei/yt-dlp-skill
- 索引：Awesome Skills / affpapa 等
- 能力：自带 `download_video.py`、`extract_audio.py`、`extract_urls.py`；支持 best / 1080p / 720p / 480p / audio；可从文本批量抽链接
- 亮点：安装路径清晰，适合「只要下载 + 提音频」的最小技能面
- 安装：

```bash
npx skills add lwmxiaobei/yt-dlp-skill --skill yt-dlp -a cursor
```

### 4. yaniv-golan/ytd-skill（交互选画质，偏 YouTube）

- 仓库：https://github.com/yaniv-golan/ytd-skill
- 定位：下载前先列可用分辨率与字幕，再让用户选
- 亮点：缺 `yt-dlp` / `ffmpeg` 时可探测并提示安装；体验偏「向导式」
- 注意：文档与示例以 YouTube 为主，国内站覆盖需自行验证

### 5. shiyunbo/hd-video-downloader（双引擎回退）

- 仓库：https://github.com/shiyunbo/hd-video-downloader
- 定位：默认 1080p、自动合并音视频、音频转 AAC；yt-dlp 失败可回退 **you-get**
- 亮点：国内站（B 站、抖音、快手、优酷等）在 you-get 路径上有额外覆盖声明
- 注意：默认写到当前工作目录，使用前建议约定输出路径

### 6. 其他可参考

| 项目 | 链接 | 备注 |
|------|------|------|
| MapleShaw/yt-dlp-downloader-skill | https://github.com/MapleShaw/yt-dlp-downloader-skill | Cursor 专用薄封装；含 `download.sh`、YouTube 403 + Cookie 说明 |
| AsuraLG yt-dlp-video-downloader | https://github.com/AsuraLG/my-ai-agent-skills | SKILL.md 触发词较全（中英）；带 `download_video.py` |
| yj1438/skills → bilibili-video | https://github.com/yj1438/skills | B 站专项：yt-dlp + 客户端离线缓存 m4s 合并 + 库清单 |

---

## 对比

| 维度 | feiskyer download-video | downloadAll | lwmxiaobei yt-dlp | ytd-skill | hd-video-downloader |
|------|-------------------------|-------------|-------------------|-----------|---------------------|
| 主定位 | 通用下载 + 视频工作流 | 国内站 / 安全工程 | 轻量下载脚本 | 交互选清晰度 | 双引擎 + 1080p 默认 |
| Cursor 安装 | ✅ `npx skills add` | ✅ | ✅ | ✅（Settings 贴仓库或 clone） | clone 到 skills 目录 |
| 下游能力 | 转写、配音同仓库 | 验真、信息查看 | 抽链、提音频 | 列字幕/分辨率 | you-get 回退 |
| 国内站适配 | 好（文档含 B 站等） | 更强（含视频号） | 依赖 yt-dlp | 需自测 | 声明较强 |
| 隐私 / Cookie | 可选 `--cookies` | 先征得同意 | 常规 Cookie 参数 | 常规 | 常规 |
| 成熟信号 | 套件安装量相对高 | 文档极细 | 索引收录多 | 交互 UX 清楚 | 功能声明完整 |

---

## 结论与建议

1. **日常通用（YouTube / B 站 / 提音频，可能还要转文字）**  
   优先安装 **feiskyer/video-skills** 的 `download-video`。

2. **国内复杂场景（视频号、Cookie 边界、要验文件）**  
   用 **loyalyonggang/downloadAll**，或与上面套件并存按场景选用。

3. **只要最小下载能力**  
   **lwmxiaobei/yt-dlp-skill** 足够。

4. **本机前置**  

```bash
pip install -U yt-dlp
# ffmpeg 本机已有则可跳过
```

5. **合规提醒**  
   仅下载有权保存的内容；各 skill 均不应被理解为绕过 DRM、会员墙或地区限制的工具。

---

## 与本仓库现状

| 项 | 状态（调研当日） |
|----|------------------|
| 视频下载类 skill | 未安装 |
| `ffmpeg` | 已有（`/usr/bin/ffmpeg`） |
| `yt-dlp` | 未检测到 |
| 相关已有调研 | `research/视频总结Skill调研.md` |

若后续选定方案，建议把安装步骤与一次真实下载验收记录补在本文「附录」或单独复盘文档中。
