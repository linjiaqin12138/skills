#!/usr/bin/env python3
"""Fetch a Xiaohongshu user profile and write profile.json, notes.json and covers/.

Only public data is read. Xiaohongshu hides note ids from logged-out visitors, so
per-note collect and comment counts are not available here; the script records that
gap in profile.json["data_quality"].

Usage:
  python3 fetch_xhs.py "https://www.xiaohongshu.com/user/profile/<uid>?xsec_token=...&xsec_source=pc_feed" -o creators/xhs-<uid>
  python3 fetch_xhs.py --from-html saved.html -o creators/xhs-<uid>
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
CST = timezone(timedelta(hours=8))
STATE_RE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(.*?)</script>", re.S)


def curl(url: str, out: str, referer: str = "https://www.xiaohongshu.com/") -> tuple[int, str]:
    cmd = [
        "curl", "-sS", "-L", "--max-time", "40",
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Language: zh-CN,zh;q=0.9",
        "-e", referer,
        url, "-o", out,
        "-w", "%{http_code} %{url_effective}",
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    meta = (p.stdout or "").strip()
    if not meta:
        return 0, (p.stderr or "").strip()
    code, _, effective = meta.partition(" ")
    return int(code or 0), effective


def load_state(html: str) -> dict:
    m = STATE_RE.search(html)
    if not m:
        raise SystemExit("没有找到 window.__INITIAL_STATE__，页面可能被风控或改版。")
    raw = m.group(1).strip().rstrip(";")
    raw = raw.replace("undefined", "null")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"__INITIAL_STATE__ 解析失败: {exc}")


def iso_cst(ms: int | None) -> str | None:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, CST).isoformat(timespec="seconds")


def pick_cover(card: dict) -> str | None:
    cover = card.get("cover") or {}
    if cover.get("urlDefault"):
        return cover["urlDefault"]
    for item in cover.get("infoList") or []:
        if item.get("url"):
            return item["url"]
    return None


def pick_followers(interactions: list[dict]) -> str | None:
    for item in interactions or []:
        if item.get("type") == "fans":
            return item.get("count")
    return None


def pick_likes_collects(interactions: list[dict]) -> str | None:
    for item in interactions or []:
        if item.get("type") == "interaction":
            return item.get("count")
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url", nargs="?", help="主页链接，需带 xsec_token")
    ap.add_argument("-o", "--out", required=True, help="输出目录")
    ap.add_argument("--from-html", help="离线页面，跳过网络请求")
    ap.add_argument("--no-covers", action="store_true")
    ap.add_argument("--limit", type=int, default=50)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    page_path = os.path.join(args.out, "profile.html")

    if args.from_html:
        with open(args.from_html, "rb") as fh:
            html = fh.read().decode("utf-8", "ignore")
        with open(page_path, "w", encoding="utf-8") as fh:
            fh.write(html)
    else:
        if not args.url:
            raise SystemExit("缺少主页链接，或改用 --from-html。")
        code, effective = curl(args.url, page_path)
        print(f"HTTP {code} {effective}")
        if code in (301, 302, 403) or "website-login" in effective or "captcha" in effective:
            raise SystemExit(
                "小红书把请求跳到了登录或验证页。请换一条新的主页链接（xsec_token 会过期），"
                "或减少请求频率后重试。"
            )
        with open(page_path, "rb") as fh:
            html = fh.read().decode("utf-8", "ignore")

    state = load_state(html)
    user = state.get("user") or {}
    page = user.get("userPageData") or {}
    basic = page.get("basicInfo") or {}
    interactions = page.get("interactions") or []

    notes: list[dict] = []
    cards: list[dict] = []
    for group in user.get("notes") or []:
        for item in group:
            card = item.get("noteCard") or {}
            info = card.get("interactInfo") or {}
            if not card.get("displayTitle"):
                continue
            cards.append(card)
            notes.append({
                "id": card.get("noteId") or None,
                "title": card.get("displayTitle", "").strip(),
                "type": card.get("type"),
                "likes": int(info.get("likedCount") or 0),
                "collects": None,
                "comments": None,
                "shares": None,
                "published_at": iso_cst(card.get("time")),
                "duration_s": None,
                "cover": None,
                "url": None,
            })

    notes = notes[: args.limit]
    cards = cards[: args.limit]

    profile = {
        "platform": "xiaohongshu",
        "handle": basic.get("nickname"),
        "user_id": urlsplit(args.url).path.rstrip("/").split("/")[-1] if args.url else None,
        "red_id": basic.get("redId"),
        "bio": basic.get("desc"),
        "location": basic.get("ipLocation"),
        "followers": pick_followers(interactions),
        "likes_collects": pick_likes_collects(interactions),
        "posted_count": page.get("posted"),
        "logged_in": bool(user.get("loggedIn")),
        "captured_at": datetime.now(CST).isoformat(timespec="seconds"),
        "source_url": args.url,
        "data_quality": [],
    }
    if not profile["logged_in"]:
        profile["data_quality"].append("未登录页面：note id 为空，收藏与评论数不可得")
    if notes and notes[0]["id"] is None:
        profile["data_quality"].append("note id 全部为空，无法打开单条笔记补数据")
    if any(n["likes"] == 0 for n in notes):
        profile["data_quality"].append("部分笔记点赞为 0，可能是页面未渲染")

    if not args.no_covers:
        cover_dir = os.path.join(args.out, "covers")
        os.makedirs(cover_dir, exist_ok=True)
        for idx, (note, card) in enumerate(zip(notes, cards), 1):
            url = pick_cover(card)
            if not url:
                continue
            name = f"{idx:02d}.jpg"
            rel = os.path.join("covers", name)
            path = os.path.join(args.out, rel)
            code, _ = curl(url, path, referer="https://www.xiaohongshu.com/")
            if code == 200 and os.path.getsize(path) > 1024:
                note["cover"] = rel
            else:
                print(f"封面下载失败: {idx} HTTP {code}")
            if idx % 6 == 0:
                print(f"封面 {idx}/{len(notes)}")

    with open(os.path.join(args.out, "profile.json"), "w", encoding="utf-8") as fh:
        json.dump(profile, fh, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "notes.json"), "w", encoding="utf-8") as fh:
        json.dump(notes, fh, ensure_ascii=False, indent=2)

    print(f"账号: {profile['handle']}  笔记: {len(notes)}  粉丝: {profile['followers']}")
    for gap in profile["data_quality"]:
        print(f"数据缺口: {gap}")
    print(f"写入: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
