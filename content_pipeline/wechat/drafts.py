"""本地草稿管理模块。

管理本地 drafts/ 目录中的草稿文件和已发布记录。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class PublishedRecord:
    """一条已发布记录。"""

    date: str
    topic_id: str
    title: str
    content_type: str
    publish_id: str = ""
    published_at: str = ""


def list_draft_files(drafts_dir: str) -> list[str]:
    """列出所有待审核的草稿文件。

    Returns:
        草稿文件路径列表（按日期排序）。
    """
    path = Path(drafts_dir)
    if not path.exists():
        return []

    files = sorted(
        [str(f) for f in path.glob("*.md")],
        key=os.path.getmtime,
    )
    return files


def read_draft(filepath: str) -> dict[str, str]:
    """读取草稿文件内容。

    Returns:
        {"title": ..., "body": ..., "full_text": ..., "content_type": ...}
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # 解析 frontmatter
    result: dict[str, str] = {"full_text": content, "filepath": filepath}

    if content.startswith("---"):
        end = content.find("---", 3)
        if end != -1:
            fm = content[3:end]
            body = content[end + 3:].strip()
            result["body"] = body

            for line in fm.strip().split("\n"):
                if ":" in line:
                    key, _, val = line.partition(":")
                    result[key.strip()] = val.strip()
    else:
        result["body"] = content

    # 从正文 H1 标题提取（如果 frontmatter 没有 title）
    if not result.get("title") or result["title"] == os.path.basename(filepath):
        body = result.get("body", "")
        for line in body.split("\n"):
            line = line.strip()
            if line.startswith("# "):
                result["title"] = line[2:].strip()
                break

    result.setdefault("title", os.path.basename(filepath))
    return result


def save_published_record(
    record: PublishedRecord,
    published_dir: str,
) -> str:
    """保存已发布记录。

    Returns:
        记录文件路径。
    """
    path = Path(published_dir)
    path.mkdir(parents=True, exist_ok=True)

    filename = f"{record.date}_{record.topic_id}.json"
    filepath = path / filename

    data = {
        "date": record.date,
        "topic_id": record.topic_id,
        "title": record.title,
        "content_type": record.content_type,
        "publish_id": record.publish_id,
        "published_at": record.published_at,
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return str(filepath)


def list_published(published_dir: str) -> list[PublishedRecord]:
    """列出所有已发布记录。

    Returns:
        PublishedRecord 列表（按日期倒序）。
    """
    path = Path(published_dir)
    if not path.exists():
        return []

    records = []
    for f in sorted(path.glob("*.json"), reverse=True):
        with open(f, "r", encoding="utf-8") as fp:
            data = json.load(fp)
        records.append(PublishedRecord(**data))

    return records
