"""研究搜索模块。

使用 DeepSeek API 进行联网搜索和信息聚合，
为每种内容类型提供定制化的研究支持。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from content_pipeline.config import Config
from content_pipeline.generation.llm_client import chat_completion
from content_pipeline.sources.base import ResearchBrief, TopicCandidate


@dataclass(frozen=True)
class SearchResult:
    title: str
    snippet: str
    url: str = ""


async def gather_research(
    topic: TopicCandidate,
    config: Config,
) -> ResearchBrief:
    """根据选题类型定制研究策略，聚合并返回研究简报。

    Args:
        topic: 选题候选
        config: 全局配置

    Returns:
        ResearchBrief 包含研究材料。
    """

    # 根据内容类型定制搜索策略
    search_instruction = _type_to_search_instruction(topic.content_type)

    system_prompt = f"""你是一个内容研究员，为微信公众号文章作者收集写作素材。

{search_instruction}

请以结构化方式回复，包含以下部分：
1. **关键概念**：文章中需要涉及的 3-5 个核心概念/术语
2. **角度建议**：2-3 个独特的写作切入角度
3. **已有观点**：对这个话题的常见看法（如果有的话，简要说明）
4. **研究笔记**：整合所有有用信息的叙事化摘要（200-500字）
"""

    user_prompt = f"""## 选题信息

**标题**：{topic.title}

**创作提示**：{topic.prompt}

{"**参考提示**：" + ", ".join(topic.reference_hints) if topic.reference_hints else ""}

请进行研究并输出结构化报告。"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        response = await chat_completion(
            messages=messages,
            model=config.models.fast_model,
            temperature=config.models.research_temperature,
            max_tokens=1500,
        )

        content = response.content

        # 简单解析结构化回复
        key_concepts = _extract_section(content, "关键概念")
        angle_suggestions = _extract_section(content, "角度建议")
        existing_perspectives = _extract_section(content, "已有观点")
        raw_notes = _extract_section(content, "研究笔记") or content

        return ResearchBrief(
            topic_id=topic.id,
            key_concepts=key_concepts,
            angle_suggestions=angle_suggestions,
            existing_perspectives=existing_perspectives,
            raw_notes=raw_notes,
        )

    except Exception:
        # 研究失败不应阻断管线——返回空简报
        return ResearchBrief(
            topic_id=topic.id,
            raw_notes=f"[研究模块调用失败，使用默认选题信息]\n{topic.prompt}",
        )


def _type_to_search_instruction(content_type: str) -> str:
    """根据内容类型返回相应的搜索指令。"""
    instructions = {
        "math_rigorous": """
**研究方向**（严肃数学科普）：
- 查阅该数学主题的标准教科书和论文中的定义
- 搜索最近的相关研究进展（如果有）
- 注意公式的精确性——宁可牺牲通俗性也要保证准确
- 如果可能，找出该定理/概念的一个具体应用场景
""",
        "math_casual": """
**研究方向**（轻松项目分享）：
- 搜索该技术/项目相关的社区讨论和教程
- 寻找常见的坑和解决方案
- 注意有哪些个人的、有趣的细节可以用
""",
        "fanfic": """
**研究方向**（少女乐队二创）：
- 查阅相关角色的官方设定和性格特征
- 搜索社区对角色关系的讨论
- 寻找可以幽默化处理的梗
- 确定一个精确的学术/科学概念作为叙事框架
""",
        "brainstorm": """
**研究方向**（脑洞故事）：
- 精确理解需要使用的核心概念（即使故事荒谬，概念要对）
- 搜索概念的有趣事实或冷门知识
- 寻找可以制造荒诞对比的材料
""",
        "essay": """
**研究方向**（随笔/杂谈）：
- 搜索相关话题的近期讨论或事件
- 寻找可以引用的具体数字或事实
- 收集可以个人化处理的素材
""",
    }
    return instructions.get(content_type, instructions["essay"])


def _extract_section(text: str, section_name: str) -> list[str]:
    """从文本中提取指定章节的内容。

    简单实现：在 text 中查找 "**{section_name}**" 标记。
    """
    marker = f"**{section_name}**"
    if marker not in text:
        return []

    # 从标记位置开始提取
    start = text.index(marker) + len(marker)
    # 找到下一个 section 标记或文本结束
    rest = text[start:]
    next_marker_idx = rest.find("**")

    if next_marker_idx == -1:
        section_text = rest
    else:
        section_text = rest[:next_marker_idx]

    # 分割为 bullet points
    lines = section_text.strip().split("\n")
    items = [
        line.lstrip("-* 0123456789.").strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]
    return [item for item in items if item]
