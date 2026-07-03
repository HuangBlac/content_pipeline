"""选题基础模型。

所有选题来源（模板、知乎、手动）统一使用本模块定义的数据结构。
"""

from __future__ import annotations

from dataclasses import dataclass, field


# 支持的内容类型
CONTENT_TYPES = frozenset({
    "math_rigorous",   # 【Mkdc】正经数学科普
    "math_casual",     # 轻松项目分享
    "fanfic",          # 【二创】少女乐队二创
    "brainstorm",      # 【脑洞】荒谬脑洞故事
    "essay",           # 杂谈/随笔
})

# 内容类型 → 标题前缀映射
TYPE_PREFIX_MAP: dict[str, str] = {
    "math_rigorous": "【Mkdc】",
    "math_casual": "",
    "fanfic": "【二创】",
    "brainstorm": "【脑洞】",
    "essay": "",
}


@dataclass(frozen=True)
class TopicCandidate:
    """一个待写作的选题。

    不可变数据对象，来源无关（模板/知乎/手动统一格式）。
    """

    id: str
    content_type: str          # math_rigorous | math_casual | fanfic | brainstorm | essay
    title: str                 # 文章标题（含类型前缀）
    prompt: str                # 核心创作提示
    reference_hints: list[str] = field(default_factory=list)
    last_used: str = ""        # 上次使用日期，""=从未使用

    def __post_init__(self):
        if self.content_type not in CONTENT_TYPES:
            raise ValueError(f"Unknown content_type: {self.content_type}")


@dataclass(frozen=True)
class ResearchBrief:
    """研究材料聚合结果。"""

    topic_id: str
    search_results: list[str] = field(default_factory=list)   # 搜索摘要
    key_concepts: list[str] = field(default_factory=list)     # 关键概念
    angle_suggestions: list[str] = field(default_factory=list) # 建议角度
    existing_perspectives: list[str] = field(default_factory=list) # 已有观点
    raw_notes: str = ""                                       # 原始研究笔记


@dataclass(frozen=True)
class ValidationResult:
    """质量校验结果。"""

    passed: bool
    auto_issues: list[str] = field(default_factory=list)       # 自动检测问题
    llm_score: int = 0                                         # LLM评分 (1-5)
    llm_feedback: str = ""                                     # LLM反馈
    content_type: str = ""
