"""模板选题加载器。

从 templates/topics.toml 加载预设选题模板，实现按权重轮换选择。
"""

from __future__ import annotations

import random
from datetime import datetime
from pathlib import Path
from typing import Any

import toml

from .base import CONTENT_TYPES, TopicCandidate


def _parse_template(raw: dict[str, Any]) -> TopicCandidate:
    """将 TOML 条目解析为 TopicCandidate。"""
    return TopicCandidate(
        id=raw["id"],
        content_type=raw["content_type"],
        title=raw["title"],
        prompt=raw.get("prompt", ""),
        reference_hints=raw.get("reference_hints", []),
        last_used=raw.get("last_used", ""),
    )


def load_templates(template_path: str) -> list[TopicCandidate]:
    """从 TOML 文件加载所有选题模板。

    Args:
        template_path: templates/topics.toml 的绝对路径。

    Returns:
        TopicCandidate 列表。
    """
    with open(template_path, "r", encoding="utf-8") as f:
        raw = toml.load(f)

    return [_parse_template(t) for t in raw.get("topics", [])]


def select_topic(
    templates: list[TopicCandidate],
    weights: dict[str, float],
    *,
    force_type: str | None = None,
) -> TopicCandidate:
    """按权重选择今日选题。

    选择策略：
    1. 按 content_type 权重随机选类型
    2. 从该类型中选择最久未使用的模板
    3. 如果该类型所有模板都用过 → 选最早使用的
    4. 如果 force_type 指定 → 跳过权重，直接选该类型

    Args:
        templates: 所有模板列表。
        weights: content_type → 权重（如 {"math_rigorous": 0.2, ...}）。
        force_type: 强制指定类型（可选）。

    Returns:
        选中的 TopicCandidate。

    Raises:
        ValueError: 如果没有可用模板。
    """
    if not templates:
        raise ValueError("No templates available")

    # 确定目标类型
    if force_type is not None:
        if force_type not in CONTENT_TYPES:
            raise ValueError(f"Unknown content_type: {force_type}")
        target_type = force_type
    else:
        # 按权重随机选类型
        types = list(weights.keys())
        type_weights = [weights[t] for t in types]
        target_type = random.choices(types, weights=type_weights, k=1)[0]

    # 筛选该类型的模板
    candidates = [t for t in templates if t.content_type == target_type]
    if not candidates:
        # 退化：如果该类型没有模板，从全部模板中选
        candidates = templates

    # 按 last_used 排序：空字符串（从未使用）排最前
    def sort_key(t: TopicCandidate) -> tuple[int, str]:
        if not t.last_used:
            return (0, "")  # 从未使用 → 最高优先级
        return (1, t.last_used)  # 使用过 → 按日期排，最早使用的最优先

    candidates.sort(key=sort_key)

    return candidates[0]


def mark_used(template_path: str, template_id: str) -> None:
    """在 TOML 文件中标记模板为已使用（更新 last_used 字段）。

    这是唯一会修改 TOML 文件的操作，且仅在选中模板后调用。
    """
    today = datetime.now().strftime("%Y-%m-%d")

    with open(template_path, "r", encoding="utf-8") as f:
        content = f.read()

    # 简单文本替换：找到对应 id 的模板，更新 last_used
    import re

    pattern = rf'(id\s*=\s*"{template_id}".*?\n.*?last_used\s*=\s*)"[^"]*"'
    replacement = rf'\1"{today}"'

    new_content = re.sub(pattern, replacement, content, count=1, flags=re.DOTALL)

    with open(template_path, "w", encoding="utf-8") as f:
        f.write(new_content)


def list_by_type(templates: list[TopicCandidate]) -> dict[str, list[TopicCandidate]]:
    """按内容类型分组列出所有模板。"""
    result: dict[str, list[TopicCandidate]] = {}
    for t in templates:
        result.setdefault(t.content_type, []).append(t)
    return result
