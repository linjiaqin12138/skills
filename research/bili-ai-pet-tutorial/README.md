# AI宠物短片 · AI真人短剧制作教程（Bilibili BV1nGbP6QEdW）
UP主：AI短视频教程教学　来源：https://www.bilibili.com/video/BV1nGbP6QEdW/　整理日期：2026-12-03

- videos/            12集原视频（480p mp4，音视频已合并）01.mp4 … 12.mp4
- audio/             16kHz单声道wav（语音识别用）
- transcripts/ocr/   **台词（推荐使用）**：从视频内嵌字幕OCR得到，带时间戳，逐帧去重；有少量错字（480p画质所致）
- transcripts/ocr_clean/  OCR进一步合并去重后的版本（便于阅读，无时间戳）
- transcripts/whisper_poor/  Whisper(large-v3-turbo)只识别了前4集，质量差，仅留档，不建议使用
- chapters/          12个教程章节源文件（Markdown，重写的教程文字，非逐字稿）
- pdf/               合并PDF：AI宠物短片_AI真人短剧制作教程.pdf（含封面、目录），book.html为排版源
- ocr.py / build_pdf.py / dl.py / asr.py  处理脚本

注意：B站当前仅发布12集（标题写全30集）。OCR文字有错字，章节为作者基于OCR语境改写的笔记，第8–12集内容较依赖OCR，个别细节（如生成模式名称）为合理推断。
