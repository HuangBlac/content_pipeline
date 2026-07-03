"""研究材料聚合模块。

将搜索结果和研究笔记聚合为结构化的研究简报，
用于后续的文章生成环节。
"""

from __future__ import annotations

from content_pipeline.config import Config
from content_pipeline.generation.llm_client import chat_completion
from content_pipeline.sources.base import ResearchBrief, TopicCandidate


async def aggregate_research(
    topic: TopicCandidate,
    research: ResearchBrief,
    config: Config,
) -> str:
    """将研究材料聚合成一页可直接嵌入生成 prompt 的研究笔记。

    Args:
        topic: 选题
        research: 研究简报
        config: 全局配置

    Returns:
        格式化的研究笔记字符串（可直接嵌入 build_article_prompt）。
    """
    # 如果研究简报内容足够丰富，直接格式化
    if research.raw_notes and len(research.raw_notes) >= 100:
        return _format_notes(research)

    # 如果内容不足，用 LLM 补全
    return await _llm_aggregate(topic, research, config)


def _format_notes(research: ResearchBrief) -> str:
    """格式化为可直接嵌入 prompt 的研究笔记。"""
    parts: list[str] = []

    if research.key_concepts:
        parts.append("### 关键概念")
        for c in research.key_concepts:
            parts.append(f"- {c}")
        parts.append("")

    if research.angle_suggestions:
        parts.append("### 建议角度")
        for a in research.angle_suggestions:
            parts.append(f"- {a}")
        parts.append("")

    if research.existing_perspectives:
        parts.append("### 现有观点（参考）")
        for p in research.existing_perspectives:
            parts.append(f"- {p}")
        parts.append("")

    if research.raw_notes:
        parts.append("### 研究笔记")
        parts.append(research.raw_notes)

    return "\n".join(parts)


async def _llm_aggregate(
    topic: TopicCandidate,
    research: ResearchBrief,
    config: Config,
) -> str:
    """用 LLM 补全研究笔记。"""
    messages = [
        {
            "role": "system",
            "content": "你是一个内容研究员。根据给定的选题信息，生成一页简洁的研究笔记供写作者参考。包含关键概念和2-3个写作角度。",
        },
        {
            "role": "user",
            "content": f"选题：{topic.title}\n创作提示：{topic.prompt}\n已有研究：{research.raw_notes}",
        },
    ]

    try:
        response = await chat_completion(
            messages=messages,
            model=config.models.fast_model,
            temperature=0.3,
            max_tokens=800,
        )
        return response.content.strip()
    except Exception:
        return _format_notes(research)
