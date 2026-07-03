"""Codex 跨模型对抗审查模块。

利用 OpenAI Codex 对生成的文章进行独立审查，
与 DeepSeek（生成者）形成跨模型质量把关。

工作流：
1. 生成文章 → 写入草稿文件
2. 调用 /codex-review：Codex 审查草稿
3. VERDICT: APPROVED → 进入草稿箱
4. VERDICT: REVISE → Claude 修订 → 重新提交（max 3 轮）
"""

from __future__ import annotations

from dataclasses import dataclass, field

from content_pipeline.config import Config
from content_pipeline.generation.article import ArticleDraft


@dataclass(frozen=True)
class CodexVerdict:
    """Codex 审查结果。"""

    is_approved: bool
    verdict: str                    # "APPROVED" | "REVISE"
    issues: list[str]               # 发现的问题
    suggestions: list[str]          # 修改建议
    rounds: int                     # 当前轮次


@dataclass(frozen=True)
class ReviewRecord:
    """一次审查的完整记录。"""

    draft: ArticleDraft
    verdicts: list[CodexVerdict]    # 每轮的审查结果
    final_approved: bool
    total_rounds: int


# ============================================================
# 审查提示模板（供 Claude Agent 使用）
# ============================================================

def build_review_prompt(draft: ArticleDraft) -> str:
    """构建审查提示——提交给 Codex 审查的完整上下文。

    此 prompt 被设计为 /codex-review 技能的输入。
    """

    prompt = f"""# 文章审查请求

请审查以下微信公众号文章草稿，从以下维度严格评估：

## 审查维度

### 1. 数学正确性（尤其 math_rigorous 类型）
- 公式是否正确？推导是否有逻辑漏洞？
- 对定理的叙述是否准确？
- 如果有简化（降维），简化是否引入了错误？

### 2. 逻辑一致性
- 论点是否自洽？
- 论证链条是否完整？有没有跳跃？
- 前后是否矛盾？

### 3. 声音一致性
- 这篇文章的类型是 **{draft.content_type}**
- 是否符合该类型的声音约束？
- 是否避免了禁止模式（鸡汤、LinkedIn腔、假谦虚、解释笑话、煽情收束）？

### 4. 可读性
- 对目标读者（数学/AI方向本科生和研究生）是否通俗易懂？
- 结构是否清晰？节奏是否合适？
- 字数是否合理？

### 5. 内容安全
- 是否包含任何敏感内容（男娘、性转、TS变身等）？
- 是否有不适当的暗示？

## 文章信息

- **标题**: {draft.title}
- **类型**: {draft.content_type}
- **模型**: {draft.model_used_article}

## 文章正文

{draft.full_text}

---

请返回审查结论：VERDICT: APPROVED 或 VERDICT: REVISE。
如果 REVISE，请逐条列出具体问题和修改建议。
"""

    return prompt


async def codex_review_draft(
    draft: ArticleDraft,
    config: Config,
) -> ReviewRecord:
    """执行 Codex 审查流程（最多 3 轮修订）。

    注意：此函数通过 Claude Code 的 /codex-review 技能实现。
    在自动化管线中，这一步由 orchestrator 调用 Claude Agent 完成。

    在当前实现中，我们生成审查提示并返回，
    实际的 Codex 交互由外部 orchestrator 或用户手动触发。

    Args:
        draft: 文章草稿
        config: 全局配置

    Returns:
        ReviewRecord 包含审查结果。
    """
    review_prompt = build_review_prompt(draft)

    # 写入审查文件
    import os
    from datetime import datetime

    date_str = datetime.now().strftime("%Y-%m-%d")
    review_dir = os.path.join(config.paths.drafts, "reviews")
    os.makedirs(review_dir, exist_ok=True)

    review_path = os.path.join(review_dir, f"{date_str}_{draft.topic_id}_review.md")
    with open(review_path, "w", encoding="utf-8") as f:
        f.write(review_prompt)

    # 返回占位记录——实际的 codex review 需要手动或 orchestrator 触发
    return ReviewRecord(
        draft=draft,
        verdicts=[],
        final_approved=False,
        total_rounds=0,
    )


def save_review_prompt(draft: ArticleDraft, drafts_dir: str) -> str:
    """保存审查提示文件，供 /codex-review 技能使用。

    Returns:
        审查提示文件路径。
    """
    import os
    from datetime import datetime

    date_str = datetime.now().strftime("%Y-%m-%d")
    review_dir = os.path.join(drafts_dir, "reviews")
    os.makedirs(review_dir, exist_ok=True)

    prompt = build_review_prompt(draft)
    filepath = os.path.join(review_dir, f"{date_str}_{draft.topic_id}_review.md")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(prompt)

    return filepath
