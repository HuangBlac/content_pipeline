"""两阶段文章生成管线。

Stage 1: 大纲生成（fast model, 低温度）
Stage 2: 全文生成（quality model, 中温度）

所有阶段用异步调用，返回不可变数据对象。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from content_pipeline.config import Config
from content_pipeline.generation.llm_client import chat_completion
from content_pipeline.generation.prompts import (
    build_article_prompt,
    build_outline_prompt,
)
from content_pipeline.sources.base import TopicCandidate


@dataclass(frozen=True)
class ArticleDraft:
    """生成的文章草稿。"""

    topic_id: str
    content_type: str
    title: str
    outline: str
    body: str
    full_text: str           # title + body
    model_used_outline: str
    model_used_article: str


async def generate_outline(
    topic: TopicCandidate,
    config: Config,
) -> str:
    """Stage 1：生成文章大纲。

    Args:
        topic: 选题
        config: 全局配置

    Returns:
        大纲文本（Markdown 格式）。
    """
    messages = build_outline_prompt(topic)

    response = await chat_completion(
        messages=messages,
        model=config.models.fast_model,
        temperature=config.models.outline_temperature,
    )

    return response.content.strip()


async def generate_article(
    topic: TopicCandidate,
    outline: str,
    config: Config,
    *,
    research_notes: str = "",
    temperature_override: float | None = None,
) -> str:
    """Stage 2：根据大纲生成全文。

    Args:
        topic: 选题
        outline: Stage 1 生成的大纲
        config: 全局配置
        research_notes: 研究材料（可选）
        temperature_override: 温度覆盖（重试时使用更高温度）

    Returns:
        完整文章文本（Markdown 格式）。
    """
    temp = temperature_override if temperature_override is not None else config.models.article_temperature

    messages = build_article_prompt(
        topic=topic,
        outline=outline,
        research_notes=research_notes,
    )

    response = await chat_completion(
        messages=messages,
        model=config.models.quality_model,
        temperature=temp,
    )

    return response.content.strip()


async def run_generation_pipeline(
    topic: TopicCandidate,
    config: Config,
    *,
    research_notes: str = "",
) -> ArticleDraft:
    """运行完整的两阶段生成管线。

    Args:
        topic: 选题
        config: 全局配置
        research_notes: 研究材料

    Returns:
        ArticleDraft 包含大纲和全文。
    """
    outline = await generate_outline(topic, config)
    body = await generate_article(
        topic=topic,
        outline=outline,
        config=config,
        research_notes=research_notes,
    )

    full_text = f"# {topic.title}\n\n{body}"

    return ArticleDraft(
        topic_id=topic.id,
        content_type=topic.content_type,
        title=topic.title,
        outline=outline,
        body=body,
        full_text=full_text,
        model_used_outline=config.models.fast_model,
        model_used_article=config.models.quality_model,
    )


def save_draft_to_file(draft: ArticleDraft, drafts_dir: str) -> str:
    """将草稿保存为 Markdown 文件。

    Returns:
        文件路径。
    """
    import os
    from datetime import datetime

    date_str = datetime.now().strftime("%Y-%m-%d")
    filename = f"{date_str}_{draft.topic_id}.md"
    filepath = os.path.join(drafts_dir, filename)

    os.makedirs(drafts_dir, exist_ok=True)

    content = f"""---
topic_id: {draft.topic_id}
content_type: {draft.content_type}
date: {date_str}
model_outline: {draft.model_used_outline}
model_article: {draft.model_used_article}
---

{draft.full_text}
"""

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

    return filepath
