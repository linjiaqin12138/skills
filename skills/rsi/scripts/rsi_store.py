#!/usr/bin/env python3
"""rsi 的确定层：发现知识库位置、查重、幂等落盘、计次、建议升格。

**不判断该写什么**（那是 agent 的事），只保证写进去的东西：
- 位置按项目已有约定发现，而不是硬编码；
- 同一条经验重复写入时合并计次，不产生同义条目；
- 累计次数达到阈值时提示升格为确定性检查；
- 写入前能出 diff，供人工确认；
- 项目里已有的原样段落不被改写。

两种文件形态：

1. **结构化条目**（本工具创建/维护）：条目标题带括号
       ## 付费验收（trace 之外真调用）
       **规则**：...
       **场景关键词**：...
       **来源**：用户指出 | 返工 | 失败验证 | 工具误用 | 环境产物
       **踩坑**：一句话
       **次数**：2
       **日期**：2026-11-26
       **状态**：约定 | 已工具化（由 <检查位置>）
       **出处**：2026-11-26 会话
2. **原样段落**（项目原有内容，如 ai-video-workspace 的 `## 付费验收`）：不解析、不改写；
   需要改成结构化条目时用 `upsert --index` 原地替换。

子命令：
    discover      发现知识库位置（JSON）
    check         查重
    diff          只打印改动，不写盘
    upsert        新增 / 合并 / 按 index 改写
    render-index  渲染 AGENTS.md 的索引段
    next-number   下一个 ADR / change / issue 编号
    migrate       列出尚未结构化的标题
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

HIT_THRESHOLD = 2
STATUS_PENDING = "约定"
STATUS_DONE_PREFIXES = ("已工具化", "已由", "已固化")

FIELD_RE = re.compile(
    r"^(?:\*\*)?(规则|场景关键词|来源|踩坑|次数|日期|状态|出处)(?:\*\*)?\s*[：:]\s*(.*)$"
)
STRUCT_TITLE_RE = re.compile(r"^## [^#].*[（(].*[)）]\s*$")
FIELD_KEYS = {
    "规则": "rule",
    "踩坑": "pitfall",
    "场景关键词": "keywords",
    "来源": "source",
    "状态": "status",
    "日期": "date",
}

KB_DIR_CANDIDATES = ("docs/conventions", "docs/memory", ".agent-memory", ".rsi", "memory")
RULE_NAME_HINTS = (
    "rule", "rules", "convention", "conventions", "pitfall", "pitfalls",
    "lesson", "lessons", "memory", "错题",
)
RULE_TITLE_HINTS = ("规则", "踩坑", "约定", "禁令", "经验")
AGENT_ENTRY_NAMES = ("AGENTS.md", "CLAUDE.md")
EXCLUDE_DIRS = {
    "node_modules", ".git", "dist", "build", "out", "coverage", "__pycache__",
    ".venv", "venv", ".next", ".turbo", "graphify-out", "vendor",
}
NUMBERED_DIRS = (
    ("docs/architecture/adr", "adr"),
    ("docs/adr", "adr"),
    ("docs/decisions", "adr"),
    ("docs/changes", "change"),
    ("docs/issues", "issue"),
)


def die(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def title_of(line: str) -> str | None:
    """`## xxx` 返回标题；`### xxx` 与更深的标题返回 None。"""
    if not line.startswith("## ") or line.startswith("###"):
        return None
    title = line[3:].strip()
    return title or None


def iter_titles(text: str) -> list[str]:
    return [t for line in text.splitlines() if (t := title_of(line))]


# ---------------------------------------------------------------- discovery


def scan_markdown(root: Path, limit: int = 2000) -> list[Path]:
    found: list[Path] = []
    for path in root.rglob("*.md"):
        rel = path.relative_to(root)
        if any(part in EXCLUDE_DIRS for part in rel.parts) or len(rel.parts) > 4:
            continue
        found.append(path)
        if len(found) >= limit:
            break
    return found


def looks_like_rule_file(path: Path) -> bool:
    name = path.name.lower()
    if any(h in name for h in RULE_NAME_HINTS):
        return True
    head = read(path)[:4000]
    titles = iter_titles(head)
    if titles and sum(any(h in t for h in RULE_TITLE_HINTS) for t in titles) >= 2:
        return True
    return path.stem.lower() in {"agents", "claude"} and any(h in head for h in RULE_TITLE_HINTS)


def kb_dirs(root: Path) -> list[Path]:
    return [root / d for d in KB_DIR_CANDIDATES if (root / d).is_dir()]


def existing_kb(root: Path, override: str | None) -> Path | None:
    if override:
        path = Path(override)
        return path if path.is_absolute() else root / path
    for d in kb_dirs(root):
        if any(looks_like_rule_file(p) for p in sorted(d.rglob("*.md"))):
            return d
    for p in sorted(scan_markdown(root)):
        if p.parent == root and looks_like_rule_file(p):
            return root
    dirs = kb_dirs(root)
    return dirs[0] if dirs else None


def index_anchor(root: Path, kb: Path | None = None) -> Path | None:
    bases = [root]
    if kb is not None and kb != root:
        bases.append(kb)
        if kb.parent != root:
            bases.append(kb.parent)
    for base in bases:
        for name in AGENT_ENTRY_NAMES + ("README.md",):
            p = base / name
            if p.is_file() and name != "README.md":
                return p
    return None


def rule_files(root: Path, kb: str | None) -> list[Path]:
    base = existing_kb(root, kb)
    if base is None or not base.exists():
        return []
    return sorted(p for p in base.rglob("*.md") if looks_like_rule_file(p))


def cmd_discover(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    if not root.is_dir():
        die(f"not a directory: {root}")
    kb = existing_kb(root, args.kb)
    files = []
    if kb is not None and kb.is_dir():
        for p in sorted(kb.rglob("*.md"))[:20]:
            if looks_like_rule_file(p):
                files.append(
                    {
                        "path": str(p.relative_to(root)) if p.is_relative_to(root) else str(p),
                        "structured_entries": len(parse_entries(read(p))),
                        "plain_titles": len(iter_titles(read(p))) - len(parse_entries(read(p))),
                    }
                )
    anchor = index_anchor(root, kb)
    fallback = next(
        (d for d in KB_DIR_CANDIDATES if (root / d).is_dir()),
        "docs/conventions" if (root / "docs").is_dir() else ".rsi",
    )
    print(
        json.dumps(
            {
                "root": str(root),
                "kb_dir": str(kb.relative_to(root)) if kb and kb.is_relative_to(root) else (str(kb) if kb else None),
                "kb_exists": bool(kb and kb.exists()),
                "rule_files": files,
                "index_anchor": str(anchor.relative_to(root)) if anchor else None,
                "numbered_docs": [{"dir": d, "tag": t} for d, t in NUMBERED_DIRS if (root / d).is_dir()],
                "fallback_choice": fallback,
                "next_steps": [
                    f"规则库：{str(kb.relative_to(root)) if kb and kb.is_relative_to(root) else kb or fallback}"
                    + ("" if kb and kb.exists() else "（不存在，需按 fallback_choice 新建）"),
                    f"索引位置：{anchor.relative_to(root) if anchor.is_relative_to(root) else anchor}"
                    if anchor
                    else "索引位置：没有 AGENTS.md / CLAUDE.md，新建一个并在其中加索引段",
                    "旧的无结构标题先用 migrate 列出，再 upsert --store --index 原地改造",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


# ---------------------------------------------------------------- parsing


def parse_entries(text: str, *, any_title: bool = False) -> list[dict]:
    """解析结构化条目。`any_title=True` 时把每个二级标题都当作条目（用于改写原样段落）。"""
    entries: list[dict] = []
    current: dict | None = None
    for line in text.splitlines():
        if line.startswith("##"):
            title = title_of(line)
            current = None
            if title and (any_title or STRUCT_TITLE_RE.match(line)):
                current = {
                    "title": title,
                    "structured": bool(STRUCT_TITLE_RE.match(line)),
                    "heading": line,
                    "lines": [],
                }
                entries.append(current)
            continue
        if current is not None:
            current["lines"].append(line)

    for e in entries:
        body_lines = e["lines"]
        e.update(rule="", pitfall="", keywords="", source="", status="", date="", hits=0, provenance=[], extra=[])
        for line in body_lines:
            stripped = line.strip()
            if not stripped or stripped == "---":
                continue
            m = FIELD_RE.match(stripped)
            if not m:
                e["extra"].append(stripped)
                continue
            key, val = m.group(1), m.group(2).strip()
            if key == "次数":
                e["hits"] = int(val) if val.isdigit() else 0
            elif key == "出处":
                if val:
                    e["provenance"].append(val)
            elif key in FIELD_KEYS:
                e[FIELD_KEYS[key]] = val
    return entries


def render_entry(e: dict) -> str:
    out = [f"## {e['title']}", "", f"**规则**：{e['rule']}"]
    if e["keywords"]:
        out.append(f"**场景关键词**：{e['keywords']}")
    if e["source"]:
        out.append(f"**来源**：{e['source']}")
    if e["pitfall"]:
        out.append(f"**踩坑**：{e['pitfall']}")
    out.append(f"**次数**：{e['hits']}")
    if e["date"]:
        out.append(f"**日期**：{e['date']}")
    out.append(f"**状态**：{e['status'] or STATUS_PENDING}")
    if e["provenance"]:
        out.append(f"**出处**：{'；'.join(e['provenance'])}")
    if e["extra"]:
        out.append("")
        out.extend(e["extra"])
    return "\n".join(out)


def norm(text: str) -> str:
    return re.sub(r"[\s`*_\"'“”‘’，。、；:：（）()【】\[\]—\-]+", "", text).lower()


def is_done(e: dict) -> bool:
    return e["status"].startswith(STATUS_DONE_PREFIXES)


def suggest_upgrade(e: dict) -> str | None:
    if e["hits"] < HIT_THRESHOLD or is_done(e):
        return None
    return (
        f"「{e['title']}」已出现 {e['hits']} 次，仍停在「{STATUS_PENDING}」。"
        "下一步应升格为确定性检查（lint / 测试 / CI / schema / 模板），并确认真会红。"
    )


def parse_incoming(path: str) -> dict:
    parsed = parse_entries("## __placeholder__\n" + Path(path).read_text(encoding="utf-8"), any_title=True)
    if not parsed:
        return {}
    parsed[0]["structured"] = True  # 即将写成结构化条目
    return parsed[0]


def find_match(entries: list[dict], title: str, rule: str) -> dict | None:
    """先按标题完全一致找；找不到再按规则正文归一化相等找。标题不同但规则不同 → 交给调用方报冲突。"""
    for e in entries:
        if title and e["title"] == title:
            return e
    nr = norm(rule)
    if nr:
        for e in entries:
            if norm(e["rule"]) == nr:
                return e
    return None


def split_header(text: str) -> tuple[str, str]:
    """第一个 `## ` 之前的内容是头部（标题 + 说明），写回时原样保留。"""
    lines = text.splitlines(True)
    for i, line in enumerate(lines):
        if line.startswith("## "):
            return "".join(lines[:i]), "".join(lines[i:])
    return "", text


def render_document(text: str, entries: list[dict], *, any_title: bool = False) -> str:
    """把文件重写一遍：结构化条目按数据渲染，其它内容原样保留。

    `entries` 里同标题出现多次时以第一个为准（`--index` 改写时只改动其中一处）。
    """
    header, body = split_header(text)
    if not header.strip():
        header = (
            "# 经验库\n\n"
            "> 由 rsi skill 维护。每条经验先写禁止项，再留一行踩坑；"
            "只写本项目特有、曾被踩过的东西。通用规范不抄进来。\n\n"
        )

    def is_entry_title(line: str) -> bool:
        title = title_of(line)
        return title is not None and (any_title or bool(STRUCT_TITLE_RE.match(line)))

    by_title: dict[str, dict] = {}
    for e in entries:
        by_title.setdefault(e["title"], e)

    # 按二级标题切块，同标题的重复块合成一处
    lines_all = body.splitlines()
    blocks: list[tuple[str, str | None]] = []  # (原文, 标题或 None)
    head_buf: list[str] = []
    i = 0
    while i < len(lines_all):
        line = lines_all[i]
        if not is_entry_title(line):
            head_buf.append(line)
            i += 1
            continue
        title = title_of(line)
        j = i + 1
        while j < len(lines_all) and not is_entry_title(lines_all[j]):
            j += 1
        block_text = "\n".join(lines_all[i:j]).rstrip("\n")
        if any(t == title for t, _ in blocks):
            # 重复块：丢弃，并把上一块尾部的分隔线一起清掉
            if blocks and blocks[-1][1] is None and set(blocks[-1][0].splitlines()) <= {"", "---"}:
                blocks.pop()
        else:
            for part in "\n".join(head_buf).split("\n---\n"):
                if part.strip():
                    blocks.append((part.strip("\n"), None))
            head_buf = []
            blocks.append((block_text, title))
        i = j
    tail = "\n".join(head_buf).strip("\n")
    if tail:
        blocks.append((tail, None))

    chunks: list[str] = []
    placed: set[str] = set()
    for raw, title in blocks:
        target = by_title.get(title) if title is not None else None
        if target is not None and target["structured"]:
            chunks.append(render_entry(target))
            placed.add(title)
        else:
            chunks.append(raw)  # 原样段落：没被改成结构化就不动它
            if title is not None:
                placed.add(title)

    for e in entries:
        if e["title"] not in placed:
            chunks.append(render_entry(e))

    chunks = [c for c in chunks if c.strip() and c.strip() != "---"]

    sep = "\n\n" if any_title else "\n\n---\n\n"
    return header.rstrip("\n") + "\n\n" + sep.join(chunks).strip("\n") + "\n"


# ---------------------------------------------------------------- commands


def emit(args: argparse.Namespace, *, target: Path, old: str, new: str, result: dict) -> int:
    if args.command == "diff":
        sys.stdout.write(
            "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), str(target), str(target)))
        )
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if old == new:
        print(json.dumps({**result, "changed": False}, ensure_ascii=False))
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(new, encoding="utf-8")
    print(f"wrote: {target}")
    print(json.dumps({**result, "changed": True}, ensure_ascii=False))
    return 0


def cmd_upsert(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    incoming = parse_incoming(args.entry_file)
    if not incoming.get("rule"):
        die("entry file 必须包含「**规则**：...」")

    if args.index >= 0:
        if not args.store:
            die("--index 需要配合 --store")
        store = Path(args.store) if Path(args.store).is_absolute() else root / args.store
        original = read(store)
        titles = iter_titles(split_header(original)[1])
        if args.index >= len(titles):
            die(f"index {args.index} 超出范围（文件里有 {len(titles)} 个二级标题）")
        entries = parse_entries(split_header(original)[1], any_title=True)
        target = entries[args.index]
        target["structured"] = True
        for key in ("rule", "pitfall", "keywords", "source"):
            if incoming.get(key):
                target[key] = incoming[key]
        if args.title:
            target["title"] = args.title
        target["hits"] = max(target["hits"], 0) + 1
        target["date"] = target["date"] or args.date
        target["provenance"].append(f"{args.date} 会话")
        new_text = render_document(original, entries, any_title=True)
        return emit(
            args,
            target=store,
            old=original,
            new=new_text,
            result={
                "action": "rewritten",
                "title": target["title"],
                "hits": target["hits"],
                "suggest": suggest_upgrade(target),
            },
        )

    if not args.file:
        die("upsert/diff 需要 --file（新建或合并），或 --store + --index（改写既有条目）")
    path = Path(args.file) if Path(args.file).is_absolute() else root / args.file
    original = read(path)
    entries = parse_entries(split_header(original)[1])
    match = find_match(entries, args.title or "", incoming["rule"])
    if match is not None:
        if norm(match["rule"]) != norm(incoming["rule"]):
            die(
                f"冲突：「{match['title']}」已有不同的规则。\n"
                f"  已有：{match['rule']}\n  新写：{incoming['rule']}\n"
                "请人工确认是改写已有条目（--store + --index），还是换一个标题。",
                code=2,
            )
        match["structured"] = True
        match["hits"] = max(match["hits"], 1) + 1
        match["date"] = match["date"] or args.date
        for key in ("keywords", "source", "pitfall"):
            if not match[key] and incoming.get(key):
                match[key] = incoming[key]
        match["provenance"].append(f"{args.date} 会话")
        suggestion = suggest_upgrade(match)
        if suggestion and "升格" not in match["status"]:
            match["status"] = f"{match['status']}；已出现 {match['hits']} 次，待升格为确定性检查"
        result = {"action": "merged", "title": match["title"], "hits": match["hits"], "suggest": suggestion}
    else:
        if not args.title:
            die("新增条目需要 --title")
        incoming["title"] = args.title
        incoming["hits"] = 1
        incoming["date"] = args.date
        incoming["status"] = incoming.get("status") or STATUS_PENDING
        incoming["provenance"] = [f"{args.date} 会话"]
        entries.append(incoming)
        result = {"action": "added", "title": args.title, "hits": 1, "suggest": None}

    return emit(args, target=path, old=original, new=render_document(original, entries), result=result)


def cmd_check(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    files = [Path(args.file)] if args.file else rule_files(root, args.kb)
    matches = []
    for f in files:
        f = f if f.is_absolute() else root / f
        for e in parse_entries(read(f)):
            if e["title"] == args.title or (args.rule and norm(e["rule"]) == norm(args.rule)):
                matches.append({"file": str(f), "title": e["title"], "hits": e["hits"], "status": e["status"]})
    print(json.dumps({"status": "hit" if matches else "new", "matches": matches}, ensure_ascii=False))
    return 0


def cmd_render_index(args: argparse.Namespace) -> int:
    result = json.loads(Path(args.result).read_text(encoding="utf-8"))
    date = result["date"]
    lines = [
        f"<!-- rsi:{date} 起 -->",
        "",
        "## 经验索引（最近）",
        "",
        "<!-- 由 rsi skill 维护：只留最近 5 条一句话规则；细则在知识库里；已工具化的从这里移除。 -->",
        f"- 知识库：`{result['kb_dir']}/`（项目通用规范不在此列，按 AGENTS.md 的指引去读）",
    ]
    for item in result["written"][:5]:
        lines.append(f"- {item['title']}：{item['rule']}")
    lines += ["", f"<!-- rsi:{date} 止 -->"]
    print("\n".join(lines))
    return 0


def cmd_next_number(args: argparse.Namespace) -> int:
    d = Path(args.dir) if Path(args.dir).is_absolute() else Path(args.root) / args.dir
    nums = [int(m.group(1)) for p in d.iterdir() if (m := re.match(r"^(\d+)", p.name))] if d.is_dir() else []
    print(f"{(max(nums) if nums else 0) + 1:04d}")
    return 0


def cmd_migrate(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    mapping = json.loads(Path(args.map).read_text(encoding="utf-8")) if args.map else {}
    report = []
    for f in rule_files(root, args.kb):
        text = read(f)
        structured = {e["title"] for e in parse_entries(text)}
        for title in iter_titles(text):
            if title in structured:
                continue
            report.append(
                {
                    "file": str(f.relative_to(root)) if f.is_relative_to(root) else str(f),
                    "title": title,
                    "index": iter_titles(text).index(title),
                    "mapped_to": mapping.get(title),
                }
            )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="rsi 记忆库确定层")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("discover", help="发现知识库位置")
    p.add_argument("--root", default=".")
    p.add_argument("--kb", help="显式指定知识库目录，跳过发现")
    p.set_defaults(func=cmd_discover)

    p = sub.add_parser("check", help="查重")
    p.add_argument("--root", default=".")
    p.add_argument("--kb")
    p.add_argument("--file")
    p.add_argument("--title", required=True)
    p.add_argument("--rule")
    p.set_defaults(func=cmd_check)

    for name in ("upsert", "diff"):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.add_argument("--file", help="新建或合并时的目标文件（相对 root）")
        p.add_argument("--store", help="改写既有条目：条目所在文件（相对 root）")
        p.add_argument("--index", type=int, default=-1, help="改写既有条目：二级标题序号（见 migrate）")
        p.add_argument("--title", help="新条目标题；改标题时也可用")
        p.add_argument("--date", required=True)
        p.add_argument("--entry-file", required=True, help="条目正文：规则 / 场景关键词 / 来源 / 踩坑")
        p.set_defaults(func=cmd_upsert, command=name)

    p = sub.add_parser("render-index")
    p.add_argument("--result", required=True)
    p.set_defaults(func=cmd_render_index)

    p = sub.add_parser("next-number")
    p.add_argument("--root", default=".")
    p.add_argument("--dir", required=True)
    p.set_defaults(func=cmd_next_number)

    p = sub.add_parser("migrate", help="列出尚未结构化的标题")
    p.add_argument("--root", default=".")
    p.add_argument("--kb")
    p.add_argument("--map")
    p.set_defaults(func=cmd_migrate)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
