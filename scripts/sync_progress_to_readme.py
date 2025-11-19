#!/usr/bin/env python3
"""
Sync a short progress summary from docs/PROGRESS.md into README.md.

The script extracts the "## 概览" and "## 关键里程碑" sections (if present),
trims them to a concise 4–6 bullet summary, and replaces the content between
the markers in README.md:

    <!-- PROGRESS_SNIPPET:START -->
    ... auto-generated ...
    <!-- PROGRESS_SNIPPET:END -->

Usage:
    python scripts/sync_progress_to_readme.py
"""

from __future__ import annotations

import os
import re
from datetime import datetime

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROGRESS_MD = os.path.join(REPO_ROOT, "docs", "PROGRESS.md")
README_MD = os.path.join(REPO_ROOT, "README.md")


def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def extract_section(md: str, heading: str) -> list[str]:
    """Extract lines under a second-level heading (## heading)."""
    pattern = rf"^##\s*{re.escape(heading)}\s*$"
    lines = md.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(pattern, line.strip()):
            start = i + 1
            break
    if start is None:
        return []
    body: list[str] = []
    for j in range(start, len(lines)):
        if lines[j].startswith("## "):
            break
        body.append(lines[j])
    return body


def collect_bullets(section_lines: list[str], limit: int) -> list[str]:
    bullets = [ln.strip()[2:].strip() for ln in section_lines if ln.strip().startswith("-")]
    if not bullets:
        # fallback: use non-empty lines
        bullets = [ln.strip() for ln in section_lines if ln.strip()]
    return bullets[:limit]


def build_snippet() -> str:
    md = read_text(PROGRESS_MD)
    overview = extract_section(md, "概览")
    milestones = extract_section(md, "关键里程碑（已完成）") or extract_section(md, "关键里程碑")

    parts: list[str] = []
    parts.extend(collect_bullets(overview, 3))
    if milestones:
        parts.extend(collect_bullets(milestones, 2))

    if not parts:
        # Default fallback snippet
        parts = [
            "后端 API、风控与执行编排已打通最小闭环（本地 Postgres）",
            "模拟券商与 Alpaca/CCXT 适配器可配置，前端原型可预览",
            "详情见进度报告：docs/PROGRESS.md",
        ]

    lines = [f"- {item}" for item in parts]
    # Always add a tail link to full report if not present
    if not any("PROGRESS.md" in ln for ln in lines):
        lines.append("- 详情见进度报告：`docs/PROGRESS.md`")
    return "\n".join(lines)


def update_readme(snippet: str) -> bool:
    readme = read_text(README_MD)
    start_marker = "<!-- PROGRESS_SNIPPET:START -->"
    end_marker = "<!-- PROGRESS_SNIPPET:END -->"

    if start_marker not in readme or end_marker not in readme:
        # Append section if markers missing
        appendix = (
            "\n\n## 项目进度（摘要）\n" + start_marker + "\n" + snippet + "\n" + end_marker + "\n"
        )
        write_text(README_MD, readme + appendix)
        return True

    pattern = re.compile(
        rf"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        re.DOTALL,
    )
    new_block = f"{start_marker}\n{snippet}\n{end_marker}"
    updated = pattern.sub(new_block, readme)
    if updated != readme:
        write_text(README_MD, updated)
        return True
    return False


def main() -> None:
    snippet = build_snippet()
    changed = update_readme(snippet)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[sync_progress_to_readme] {stamp} changed={changed}")


if __name__ == "__main__":
    main()

