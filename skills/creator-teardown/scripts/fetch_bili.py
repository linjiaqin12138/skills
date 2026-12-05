#!/usr/bin/env python3
"""Best-effort Bilibili space fetcher.

Bilibili rate-limits anonymous API calls (-799) and sometimes asks for wbi signing
(-352). This script makes one list request per page and stops with a clear message
instead of retrying, so the account is not pushed further into the risk bucket.

Usage:
  python3 fetch_bili.py https://space.bilibili.com/123456 -o creators/bili-123456
  python3 fetch_bili.py 123456 -o creators/bili-123456 --pages 2
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CST = timezone(timedelta(hours=8))


def get_json(url: str, referer: str) -> dict:
    cmd = [
        "curl", "-sS", "--max-time", "20",
        "-H", f"User-Agent: {UA}",
        "-H", "Accept: application/json, text/plain, */*",
        "-H", "Accept-Language: zh-CN,zh;q=0.9",
        "-e", referer,
        url,
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f"返回不是 JSON（HTTP 可能被拦）: {p.stdout[:200]}")


def fail(code: int, message: str) -> None:
    hint = {
        -799: "请求过于频繁。等 10–30 分钟，或换网络后再跑。",
        -352: "触发 wbi 风控。打开一次空间页、带上浏览器 cookie 再试，或让用户导出 JSON。",
        -404: "mid 不存在。",
    }.get(code, "接口返回错误。")
    raise SystemExit(f"B站接口 {code}: {message}。{hint}")


def length_to_seconds(text: str) -> int | None:
    if not text or ":" not in text:
        return None
    parts = [int(x) for x in text.split(":")]
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def parse_items(vlist: list[dict]) -> list[dict]:
    out = []
    for item in vlist:
        out.append({
            "id": item.get("bvid"),
            "title": item.get("title", "").strip(),
            "type": "video",
            "likes": None,
            "views": item.get("play"),
            "collects": item.get("favorites"),
            "comments": item.get("comment"),
            "shares": None,
            "danmaku": item.get("video_review"),
            "duration_s": length_to_seconds(item.get("length", "")),
            "published_at": datetime.fromtimestamp(item.get("created", 0), CST).isoformat(timespec="seconds"),
            "cover": None,
            "url": f"https://www.bilibili.com/video/{item.get('bvid')}",
            "cover_remote": item.get("pic"),
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="空间链接或 mid")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--pages", type=int, default=1)
    ap.add_argument("--ps", type=int, default=50)
    args = ap.parse_args()

    m = (
        re.search(r"space\.bilibili\.com/(\d+)", args.target)
        or re.search(r"^\s*(\d+)\s*$", args.target)
        or re.search(r"(\d{3,})", args.target)
    )
    if not m:
        raise SystemExit("没有从链接里解析出 mid。")
    mid = m.group(1)
    referer = f"https://space.bilibili.com/{mid}"
    os.makedirs(args.out, exist_ok=True)

    notes: list[dict] = []
    total = None
    for page in range(1, args.pages + 1):
        url = (
            "https://api.bilibili.com/x/space/arc/search"
            f"?mid={mid}&ps={args.ps}&pn={page}&order=pubdate"
        )
        data = get_json(url, referer)
        if data.get("code") != 0:
            fail(data.get("code", -1), data.get("message", ""))
        payload = data["data"]
        total = payload["page"]["count"]
        notes.extend(parse_items(payload["list"]["vlist"]))
        print(f"第 {page} 页: {len(payload['list']['vlist'])} 条，累计 {len(notes)}/{total}")

    cover_dir = os.path.join(args.out, "covers")
    os.makedirs(cover_dir, exist_ok=True)
    for idx, note in enumerate(notes, 1):
        remote = note.pop("cover_remote", None)
        if not remote:
            continue
        rel = os.path.join("covers", f"{idx:02d}.jpg")
        cmd = [
            "curl", "-sS", "--max-time", "30",
            "-H", f"User-Agent: {UA}", "-e", referer,
            remote, "-o", os.path.join(args.out, rel),
        ]
        subprocess.run(cmd, capture_output=True)
        if os.path.exists(os.path.join(args.out, rel)) and os.path.getsize(os.path.join(args.out, rel)) > 1024:
            note["cover"] = rel
        if idx % 10 == 0:
            print(f"封面 {idx}/{len(notes)}")

    profile = {
        "platform": "bilibili",
        "handle": None,
        "user_id": mid,
        "bio": None,
        "location": None,
        "followers": None,
        "likes_collects": None,
        "posted_count": total,
        "logged_in": False,
        "captured_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source_url": referer,
        "data_quality": [
            "列表接口不含点赞，likes 为空；如需点赞，逐条取 view 接口（未实现，避免风控）",
            "账号昵称与粉丝数未取，可在报告里留空或手动补",
        ],
    }

    with open(os.path.join(args.out, "profile.json"), "w", encoding="utf-8") as fh:
        json.dump(profile, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "notes.json"), "w", encoding="utf-8") as fh:
        json.dump(notes, fh, ensure_ascii=False, indent=2)

    print(f"mid {mid}: {len(notes)} 条，总投稿 {total}")
    print(f"写入: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
