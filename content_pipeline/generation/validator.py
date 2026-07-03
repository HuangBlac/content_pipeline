"""文章质量校验模块。

两阶段校验：
1. 自动检测：正则扫描 + 结构检查 + 敏感内容过滤（无 LLM 调用）
2. LLM 评估：声音一致性评分 + 内容类型匹配度
"""

from __future__ import annotations

import re

from content_pipeline.config import Config
from content_pipeline.generation.llm_client import chat_completion
from content_pipeline.sources.base import TYPE_PREFIX_MAP, ValidationResult


# ============================================================
# 禁止短语正则（中文）
# ============================================================

FORBIDDEN_PHRASES: list[tuple[str, str]] = [
    # 鸡汤类
    (r"坚持就是胜利", "鸡汤：坚持就是胜利"),
    (r"让我们一起", "鸡汤：让我们一起"),
    (r"在这个快节奏的时代", "鸡汤开场：在这个快节奏的时代"),
    (r"成功没有捷径", "鸡汤：成功没有捷径"),
    (r"人生的意义在于", "鸡汤：人生的意义在于"),
    # LinkedIn 腔
    (r"很荣幸.{1,20}分享", "LinkedIn腔：很荣幸...分享"),
    (r"Excited to share", "LinkedIn腔：Excited to share"),
    (r"这是我的思考", "LinkedIn腔：这是我的思考"),
    (r"希望对大家有.{1,10}帮助", "伪善：希望对大家有帮助"),
    # 假谦虚
    (r"写得不好[，,]但是", "假谦虚：写得不好但是"),
    (r"只是.{1,5}个人想法", "假谦虚：只是个人想法"),
    (r"以上只是.{1,10}浅见", "假谦虚：只是浅见"),
    # 煽情
    (r"这就是.{1,20}的美丽", "煽情：这就是...的美丽"),
    (r"让我们珍惜", "鸡汤：让我们珍惜"),
    # 敏感内容 (C 寄存器)
    (r"男娘", "敏感内容：男娘"),
    (r"性转", "敏感内容：性转"),
    (r"TS.?变身", "敏感内容：TS变身"),
    (r"异世界人妻", "敏感内容：异世界人妻"),
    (r"女装", "敏感内容：女装"),
    (r"小阴茎", "敏感内容：小阴茎"),
    (r"尿道", "敏感内容：尿道"),
    (r"导尿袋", "敏感内容：导尿袋"),
    (r"硅胶垫", "敏感内容：硅胶垫"),
]

# 敏感内容关键词（正则匹配 → 直接丢弃）
SENSITIVE_PATTERNS = [
    re.compile(r"男娘"),
    re.compile(r"性转"),
    re.compile(r"TS.?变身"),
    re.compile(r"异世界人妻"),
    re.compile(r"女装"),
    re.compile(r"小阴茎"),
    re.compile(r"尿道"),
    re.compile(r"导尿袋"),
    re.compile(r"硅胶垫"),
]


def _has_sensitive_content(text: str) -> list[str]:
    """检测文本是否包含敏感内容。

    Returns:
        匹配到的敏感词列表（空列表 = 安全）。
    """
    matches: list[str] = []
    for pattern in SENSITIVE_PATTERNS:
        if pattern.search(text):
            matches.append(pattern.pattern)
    return matches


def auto_check(text: str, content_type: str) -> list[str]:
    """自动检测文章质量问题（无 LLM 调用）。

    Args:
        text: 文章全文
        content_type: 期望的内容类型

    Returns:
        检测到的问题列表。空列表 = 通过。
    """
    issues: list[str] = []

    # 1. 敏感内容检测（CRITICAL）
    sensitive = _has_sensitive_content(text)
    if sensitive:
        for s in sensitive:
            issues.append(f"CRITICAL: 敏感内容检测到 '{s}' —— 整篇丢弃")

    # 2. 禁止短语扫描
    for pattern, description in FORBIDDEN_PHRASES:
        if re.search(pattern, text):
            issues.append(f"禁止短语: {description}")

    # 3. 标题前缀检查
    expected_prefix = TYPE_PREFIX_MAP.get(content_type, "")
    if expected_prefix:
        # 检查标题是否有正确前缀（在 frontmatter 或正文第一行）
        first_line = text.strip().split("\n")[0] if text else ""
        if expected_prefix not in first_line and expected_prefix not in text[:200]:
            issues.append(f"标题前缀缺失: 期望 {expected_prefix}")

    # 4. 结构检查
    if len(text) < 800:
        issues.append(f"字数过少: {len(text)} < 800")
    if len(text) > 5000:
        issues.append(f"字数过多: {len(text)} > 5000")

    # 5. 标题检查
    if not re.search(r"^#+\s", text, re.MULTILINE):
        issues.append("缺少 Markdown 标题")

    return issues


async def llm_evaluate(
    text: str,
    content_type: str,
    config: Config,
) -> tuple[int, str]:
    """用 LLM 评估文章质量（声音一致性 + 内容类型匹配度）。

    Args:
        text: 文章全文
        content_type: 期望的内容类型
        config: 全局配置

    Returns:
        (评分 1-5, 反馈文本)
    """
    eval_prompt = f"""请评估以下微信公众号文章，从以下维度打分（1-5，5=完美）：

1. **声音一致性**：是否符合 D「网」声寄存器（数学/AI概念的幽默使用、知识荒诞化、自我瓦解结构、不煽情）
2. **内容类型匹配**：这是一篇 {content_type} 类型的文章，是否符合该类型的要求
3. **禁止模式**：是否避免了鸡汤、LinkedIn腔、假谦虚、解释笑话等问题
4. **整体可读性**：结构是否清晰，节奏是否合适

对每个维度给出评分和简短理由。最后给出总分（1-5）。

=== 文章内容 ===
{text[:3000]}

请以 JSON 格式回复：
{{"scores": {{"voice": 0, "type_match": 0, "forbidden_avoid": 0, "readability": 0}}, "total": 0, "feedback": "..."}}
"""

    messages = [
        {
            "role": "system",
            "content": "你是一个文章质量评估器。客观评价，不讨好。",
        },
        {"role": "user", "content": eval_prompt},
    ]

    try:
        response = await chat_completion(
            messages=messages,
            model=config.models.fast_model,
            temperature=0.15,
            max_tokens=500,
        )

        # 尝试解析 JSON 响应
        import json

        content = response.content.strip()
        # 处理可能的 markdown code block
        if content.startswith("```"):
            lines = content.split("\n")
            content = "\n".join(lines[1:-1])

        data = json.loads(content)
        score = int(data.get("total", 3))
        feedback = data.get("feedback", "")
        return (max(1, min(5, score)), feedback)

    except (json.JSONDecodeError, KeyError, ValueError):
        return (3, "LLM 评估解析失败，默认 3 分")
    except Exception:
        return (3, f"LLM 评估调用失败")


async def full_validation(
    text: str,
    content_type: str,
    config: Config,
) -> ValidationResult:
    """完整校验流程：自动检测 + LLM 评估。

    Args:
        text: 文章全文
        content_type: 期望的内容类型
        config: 全局配置

    Returns:
        ValidationResult。
    """
    auto_issues = auto_check(text, content_type)

    # 如果有敏感内容，直接失败
    has_critical = any("CRITICAL" in issue for issue in auto_issues)
    if has_critical:
        return ValidationResult(
            passed=False,
            auto_issues=auto_issues,
            llm_score=0,
            llm_feedback="敏感内容触发拦截",
            content_type=content_type,
        )

    # LLM 评估
    score, feedback = await llm_evaluate(text, content_type, config)

    # 综合判定
    non_critical_issues = [i for i in auto_issues if "CRITICAL" not in i]
    passed = score >= 3 and len(non_critical_issues) <= 2

    return ValidationResult(
        passed=passed,
        auto_issues=auto_issues,
        llm_score=score,
        llm_feedback=feedback,
        content_type=content_type,
    )
