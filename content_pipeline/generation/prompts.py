"""Prompt 模板系统。

为每种内容类型构建专属的 system prompt + 大纲引导，
确保生成的文章符合该类型的声音约束和结构要求。
"""

from __future__ import annotations

from content_pipeline.sources.base import TopicCandidate
from content_pipeline.voice.profile import (
    FORBIDDEN_PATTERNS_PROMPT,
    get_forbidden_prompt,
    get_mkdc_prompt,
    get_register_D_prompt,
)

# ============================================================
# 内容类型 → 大纲结构模板
# ============================================================

OUTLINE_GUIDES: dict[str, str] = {
    "math_rigorous": """
## 大纲结构：严谨数学科普

1. **问题提出**：为什么这个问题重要？哪个场景下会遇到？
2. **严格定义**：给出精确的数学定义和公式。
3. **降维直觉**：用具体例子或类比建立直观理解（降维但不降准）。
4. **定理/例子验证**：一个完整例子展示理论如何工作。
5. **延伸阅读**：给出进一步学习的路径。
""",

    "math_casual": """
## 大纲结构：轻松项目分享

1. **项目背景**：这个项目从哪来的灵感？最初想解决什么问题？（1-2段）
2. **踩坑记录**：具体遇到了哪些技术问题？用荒诞比喻描述。（2-3段）
3. **灵光一现**：某个时刻突然想通的解决方案。（2段）
4. **现在状态**：项目目前做到哪了？（1段）
5. **反高潮收尾**："反正就跑通了"或类似平淡收尾。（1段）
""",

    "fanfic": """
## 大纲结构：少女乐队二创

1. **场景设定**：什么时间、什么地点、什么异常事件。（1-2段）
2. **角色互动**：每个角色对事件的反应——保持角色原作的性格。（3-4段）
3. **知识荒诞化插入**：用精确的学术概念重新框架叙事。（1-2段）
4. **元叙事破壁**：某个角色或叙述者意识到"我们在一篇同人文里"。（1段）
5. **平淡/开放收尾**：不煽情，不总结，让读者自己回味。（1段）
""",

    "brainstorm": """
## 大纲结构：脑洞小故事

1. **荒谬前提**：提出一个完全荒谬但在逻辑上可研究的问题。（1-2段）
2. **严肃展开**：用真实的数学/科学方法去分析这个荒谬问题。越认真越好笑。（3-4段）
3. **论证升级**：引入更高级的概念，让荒谬正式化。（1-2段）
4. **自我瓦解**：承认"净全是扯淡"或框架开始崩溃。（1段）
5. **收割句**：一个短句切断所有积累的张力。
""",

    "essay": """
## 大纲结构：杂谈/随笔

1. **个人经历锚点**：从一个具体的、有质感的生活细节出发。（1-2段）
2. **普遍化观察**：把这个细节联系到更普遍的现象或思考。（2段）
3. **自我打断**：质疑自己刚才的观察是不是想太多了。（1段）
4. **再展开**：不管刚才的自我打断，继续展开。（1-2段）
5. **平淡收尾**：不做总结，只是结束。像日记的最后一行。
""",
}

# ============================================================
# System Prompt 构建
# ============================================================


def build_system_prompt(content_type: str) -> str:
    """根据内容类型组装完整的 system prompt。

    Args:
        content_type: math_rigorous | math_casual | fanfic | brainstorm | essay

    Returns:
        完整的 system prompt 字符串。
    """
    parts: list[str] = []

    # 1. 全局身份
    parts.append(
        "你是微信公众号「[账号名]」的作者，写作代号「浅草真纪」。"
        "你的读者是数学/AI交叉方向的本科生和研究生，"
        "以及亚文化（MyGO/BanG Dream/邦邦）爱好者。"
    )

    # 2. 声音寄存器
    if content_type == "math_rigorous":
        parts.append(get_mkdc_prompt())
    else:
        parts.append(get_register_D_prompt())

    # 3. 大纲结构指引
    outline_guide = OUTLINE_GUIDES.get(content_type, "")
    if outline_guide:
        parts.append(outline_guide)

    # 4. 结构规则（通用）
    parts.append("""
## 通用规则
- 标题使用 Markdown h2 (##)。
- 小节标题使用 h3 (###)。
- 公式使用 $$...$$ 或 $...$（LaTeX）。
- 段落之间空一行。
- 文章开头不要重复标题。
- 文章末尾加一条分隔线 `---` 然后加上账号信息行。
""")

    # 5. 全局禁止
    parts.append(get_forbidden_prompt())

    # 6. 内容安全过滤
    parts.append("""
## 内容安全过滤 (CRITICAL)

如果你的回复中包含以下任何内容，将触发自动拦截：
- 男娘、性转、TS变身、异世界人妻
- 与未成年人相关的任何性暗示
- 尿道、导尿袋、硅胶垫等医学术语
- C 寄存器（体声）的任何内容

如果文章自然触及这些话题的边界，立刻转开。
""")

    return "\n\n".join(parts)


def build_outline_prompt(topic: TopicCandidate) -> list[dict[str, str]]:
    """构建 Stage 1（大纲生成）的 prompt。

    Returns:
        messages 列表。
    """
    system_prompt = build_system_prompt(topic.content_type)

    # 额外添加大纲生成指令
    system_prompt += """

## 当前任务：生成文章大纲

请根据以下选题，生成一个结构化的文章大纲。
不要写全文——只写大纲。每个小节给出 1-2 句内容摘要。
格式：
```
## [文章标题]

### 第1节：[小节标题]
[1-2句内容摘要]

### 第2节：[小节标题]
[1-2句内容摘要]
...
```
"""

    user_prompt = f"""## 选题信息

**标题**：{topic.title}

**创作提示**：{topic.prompt}

{f"**参考来源**：{', '.join(topic.reference_hints)}" if topic.reference_hints else ""}

请生成大纲。"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_article_prompt(
    topic: TopicCandidate,
    outline: str,
    research_notes: str = "",
) -> list[dict[str, str]]:
    """构建 Stage 2（全文生成）的 prompt。

    Args:
        topic: 选题
        outline: Stage 1 生成的大纲
        research_notes: 研究材料（可选）

    Returns:
        messages 列表。
    """
    system_prompt = build_system_prompt(topic.content_type)

    system_prompt += """

## 当前任务：生成完整文章

根据以下大纲生成完整的微信公众号文章（Markdown 格式）。

### 要求
- 总字数 1200-3500 字之间。
- 严格按照大纲结构展开。
- 文章开头直接进入内容（不要重复标题）。
- 数学公式用 $$...$$ 或 $...$ 包裹。
- 使用具体的数字、名词、细节——不要用"很多"、"非常"、"极其"。
- 按照你所属的声音寄存器写作。
"""

    user_prompt = f"""## 选题

**标题**：{topic.title}

**创作提示**：{topic.prompt}

## 大纲

{outline}

{f"## 研究笔记\n\n{research_notes}" if research_notes else ""}

请根据以上大纲生成完整的微信公众号文章（Markdown 格式）。
不要包含 frontmatter，直接开始正文。"""

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
