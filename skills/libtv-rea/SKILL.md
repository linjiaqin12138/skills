---
name: libtv-project-analysis
description: 把一个公开的 LibTV 项目详情页（https://www.libtv.com/detail/<id>）里的画布原样拆出来，按分组整理全部图片、视频、音频和提示词，做成 answer-me-with-html 页面，并给出可打开的在线预览链接。用户给出 LibTV 项目链接、要求原封不动整理其中的素材和提示词时使用。
---

# LibTV 项目分析与整理

目标是**原样收录**，不是改写。提示词、节点名、分组、参考素材序号都按项目原文保留。项目本身缺的图、已经删掉的引用，要标出来，不要补。

交付物是一份 answer-me-with-html 页面，外加一个能在浏览器直接打开的在线预览链接。不要只给本地文件。

本 skill 自带两个脚本：

- `scripts/extract_snapshot.py`：从详情页 HTML 解出画布快照 `snapshot.json` 和项目信息 `project.json`。
- `scripts/verify_prompts.py`：核对页面里的提示词是否与快照逐字一致。

## 1. 下载详情页

```bash
curl -L -o page.html "https://www.libtv.com/detail/<id>"
```

公开详情页的 HTML 里已经内嵌完整画布，不需要登录，也不需要打开浏览器。先确认下载到的是 HTML，而不是登录页或空壳。

## 2. 解出画布快照

```bash
python3 scripts/extract_snapshot.py page.html --out-dir ./work
```

已经核对过的事实：

- 画布在一个 Next.js flight 文本块里，标记形如 `ad:T<hex>,`。`<hex>` 是**解码后** JSON 的 UTF-8 字节长度，不是 HTML 里这段转义文本的长度。
- 这段内容在 JS 字符串中，引号被反斜杠转义（`{\"nodes\":...`）。要先按 JS 字符串规则解码，再 `json.loads`。
- 这段 JSON 后面紧跟着下一个 flight 记录。按解码后对象的花括号配对截断，不要按 `<hex>` 去截 HTML 里的转义文本。
- 脚本会打印 `declared_utf8_bytes` 和 `decoded_utf8_bytes`。两者不一致就停下来查，不要继续整理。
- 快照顶层只有 `nodes`、`edges`、`savedAt`（毫秒时间戳）。

项目信息在另一段同样被转义的 JSON 里，键是 `initialDetail`。常用字段：

| 字段 | 含义 |
|------|------|
| `name` | 项目名 |
| `description` | 简介原文 |
| `nickname` | 作者昵称 |
| `tags[].tagLabel` | 标签 |
| `coverUrl` | 项目封面 |
| `finalOutput` | 成片视频 |
| `snapshotData` | 值为 `"$ad"`，指向画布块 |

`savedAt` 报告给用户时换算成用户所在时区。

## 3. 节点和分组

- 节点 `type`：`group`、`image`、`video`、`audio`。
- id 前缀：`g-` 分组，`i-` 图片，`v-` 视频，`a-` 音频。
- 分组的 `data.childNodeIds` 是子节点，顺序就是画布顺序。按这个顺序列出，不要按字母重排。
- 不在任何分组 `childNodeIds` 里的媒体节点，放到最后的「未分组」。
- 媒体节点的 `data.url` 是列表，`data.name` 是节点名。视频可能另有 `data.poster`。
- 生成参数在 `data.params`，可能是对象，也可能是 JSON 字符串，两种都要能读。上传的素材节点没有 `params`，也就没有提示词。
- `params` 常见键：`prompt`、`model`、`modeType`、`scene`、`count`、`settings`、`advancedSettings`、`cameraControl`、`fineTuneModels`、`imageList` / `imageListOrder`、`videoList` / `videoListOrder`、`audioList` / `audioListOrder`、`mixedList` / `mixedListOrder`、`textList`。
- `edges` 每条有 `source` 和 `target`。每个节点列出输入连线和输出连线。连线另一端的节点如果已经不在快照里，写「已不存在」。

先统计各类型节点数，并列出每个分组的子节点，确认没有漏节点，再开始排页面。

## 4. 提示词逐字保留

- 提示词原文是 `params.prompt`。放进页面的 text 代码块，不改写、不补全、不翻译。
- 原文里的空位保持原样。例如出现「以 和 和 为主角」，说明这是原文如此，不要替作者补角色名。
- 页面做好后核对：

```bash
python3 scripts/verify_prompts.py ./work/snapshot.json page.html
```

每一条非空提示词都必须逐字出现在页面代码块中，包括占位符、空格和换行。有不一致就改页面，不要改快照。

### 占位符序号

序号从 1 数起：

- `{{Mixed N}}` 对应该节点 `mixedListOrder` 的第 N 项
- `{{Image N}}` 对应该节点 `imageListOrder` 的第 N 项
- `{{Audio N}}` 对应 `audioListOrder` 的第 N 项
- `{{Video N}}` 对应 `videoListOrder` 的第 N 项

某个 `*ListOrder` 不存在、但对应的 `*List` 存在时，用 `*List` 自身的顺序。

每个有参考素材的节点，在提示词下面列一张表：序号、素材名、节点 id、类型和所在分组、缩略图。用提示词里「{{Mixed N}} 是某某」这类句子抽查，序号查到的素材名要和描述一致。

`imageListOrder` 可能引用画布上已经删掉的节点，此时对应的 `imageList` 里没有这一项。页面写明「引用的节点已被删除」，不要猜那是什么素材。

## 5. 缺失不要补

`params.count` 大于该节点 `data.url` 的个数时，说明生成了多张，但节点只保存了一部分。在节点信息里标注「count=N，但只保存了 M 个输出」，不要生成、不要找替代图。

## 6. 下载媒体

把节点输出、项目封面和成片下载到本地 `media/`，保持原文件，不转码。

- 用文件头确认视频是真实 MP4（常见 `ftypisom`）。
- 页面里的图片必须用本地文件。answer-me-with-html 会把本地图片嵌成 data URI，远程图片地址加载不了。
- 单张嵌入图上限 5MB。超限的原图改用缩略图展示，并写明原图的本地路径和原始地址。
- 视频封面用 ffmpeg 从约 0.5 秒处抽一帧，做成 jpeg poster。

## 7. 让视频和音频在页面里能播放

LibTV 的 mp4 地址，响应的 `Content-Type` 可能是 `application/octet-stream` 或 `text/plain`。文件本身是 MP4，但 Chrome 的 `<video>` 会报 `MEDIA_ERR_SRC_NOT_SUPPORTED`。不要因为文件能下载，就认为页面里能播。

处理：

1. 把原文件原样上传到对象存储，设置 `Content-Type: video/mp4`（音频同理，用正确的音频类型）。
2. 页面 `<video src>` / `<audio src>` 指向这个地址。
3. 用 `curl -I` 核对：HTTP 200、大小与本地原文件一致、Content-Type 正确。

answer-me-with-html 页面默认 CSP 是 `media-src data:`，会拦住远程媒体。渲染完成后再改生成的 HTML，**只**把媒体所在主机加进 `media-src`。不要手写整页 HTML 或 CSS。视频和音频用草稿里的 `html` 代码块放入：

```html
<video controls preload="none" playsinline poster="..." src="..."></video>
<audio controls preload="none" src="..."></audio>
```

不要把几百 MB 的视频 base64 嵌进 HTML。

如果对象存储对文件强制加下载头（`Content-Disposition: attachment`），直接打开媒体链接会变成下载，但页面里的 `<video>` 仍可播放。对象是公开链接时，交付时告诉用户这些文件可以公开访问。不要在 skill、仓库或给用户的消息里写入存储密钥。

本地离线版可以把 `src` 指向本地 `media/`，并把 CSP 的 `media-src` 加上 `file:`。

## 8. 页面结构

用 answer-me-with-html 写 markdown 草稿再渲染，不要手写页面。草稿 frontmatter 示例：

```markdown
---
template: doc
theme: paper
title: <项目名> · LibTV 项目完整整理
subtitle: 图片、视频、音频与提示词，按画布分组原样收录
lang: zh
---
```

章节：

1. **项目信息与成片**：作者、标签、快照保存时间、来源链接、简介原文、封面、成片播放器。
2. **占位符序号规则**：写清上一节的对应关系。
3. **按画布分组**：每个分组一节，组内按 `childNodeIds` 顺序。
4. **未分组**：有才写。

每个节点一节，信息用 kv 块，至少包括：节点名、节点 id、类型、所在分组、action、模型、modeType、settings、advancedSettings、生成数量 count、尺寸、输入连线、输出连线。有缺失时加一行「注意」。然后依次是：提示词原文、参考素材序号表、输出媒体和原始地址。

## 9. 在线预览

审阅页必须同时给出可打开的在线预览链接。

- 用能让浏览器直接打开 HTML 的静态托管。这次实际用的是 ship.page（`https://*.ship.place/`）。
- ship.page 免费版有体积上限（zip 25MB、解压后 100MB）。视频合计常常更大，所以托管上只放 HTML，视频留在对象存储。
- 未认领的页面大约 7 天失效。把失效时间换成用户时区写进交付说明。认领链接和 token 只留在本地记录，不要提交，不要发给用户。
- 若某个对象存储对 HTML 也强制下载，就不能用它托管预览页。
- 发布后检查：curl 返回 200 且 `Content-Type` 为 `text/html`，线上内容和本地 HTML 逐字节一致。

## 10. 交付前验收

- 按类型统计的节点数，和分组清单加未分组对得上。
- `verify_prompts.py` 显示全部提示词逐字一致。
- 每个页面内的视频、音频地址返回 200，且 Content-Type 正确。
- 用浏览器或无头浏览器确认播放器能读到元数据和首帧。只验证到这一步时，如实说没有完整播完，不要说已经看完。
- 项目本身缺失的输出、已删除的引用，页面里都有标注。
- 给用户的说明写清：在线链接、失效时间、各类节点数量、提示词条数和核对结果、缺失项。
