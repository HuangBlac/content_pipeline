"""配置加载模块。

从 config.toml 和 .env 加载配置，返回不可变数据对象。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import toml
from dotenv import load_dotenv


@dataclass(frozen=True)
class PipelineConfig:
    daily_articles: int
    review_required: bool
    auto_publish: bool


@dataclass(frozen=True)
class ModelsConfig:
    fast_model: str
    quality_model: str
    outline_temperature: float
    article_temperature: float
    research_temperature: float
    max_retries: int


@dataclass(frozen=True)
class ContentTypesConfig:
    weights: dict[str, float]
    descriptions: dict[str, str]


@dataclass(frozen=True)
class VoiceConfig:
    default_register: str
    profile_dir: str


@dataclass(frozen=True)
class WeChatConfig:
    appid: str
    appsecret: str
    draft_prefix: str


@dataclass(frozen=True)
class PathsConfig:
    templates: str
    drafts: str
    published: str
    state: str
    voice_profiles: str


@dataclass(frozen=True)
class ArticleConfig:
    min_chars: int
    max_chars: int
    codex_max_rounds: int


@dataclass(frozen=True)
class SafetyConfig:
    banned_patterns: list[str]


@dataclass(frozen=True)
class Config:
    pipeline: PipelineConfig
    models: ModelsConfig
    content_types: ContentTypesConfig
    voice: VoiceConfig
    wechat: WeChatConfig
    paths: PathsConfig
    article: ArticleConfig
    safety: SafetyConfig
    project_root: Path


def _load_toml(path: Path) -> dict[str, Any]:
    """加载 TOML 文件，返回原始字典。"""
    with open(path, "r", encoding="utf-8") as f:
        return toml.load(f)


def _resolve_path(project_root: Path, relative: str) -> str:
    """将相对路径解析为绝对路径字符串。"""
    return str((project_root / relative).resolve())


def load_config(project_root: Path | None = None) -> Config:
    """从 config.toml 和 .env 加载完整配置。

    Args:
        project_root: 项目根目录。默认自动检测（从当前文件向上两级）。

    Returns:
        不可变的 Config 对象。
    """
    if project_root is None:
        project_root = Path(__file__).resolve().parent.parent

    # 加载 .env
    load_dotenv(project_root / ".env")

    # 加载 config.toml
    raw = _load_toml(project_root / "config.toml")

    pipeline = PipelineConfig(**raw["pipeline"])
    models = ModelsConfig(**raw["models"])
    content_types = ContentTypesConfig(
        weights=raw["content_types"]["weights"],
        descriptions=raw["content_types"]["descriptions"],
    )
    voice = VoiceConfig(**raw["voice"])

    wechat = WeChatConfig(
        appid=os.environ.get("WECHAT_APPID", ""),
        appsecret=os.environ.get("WECHAT_APPSECRET", ""),
        draft_prefix=raw["wechat"]["draft_prefix"],
    )

    paths = PathsConfig(
        templates=_resolve_path(project_root, raw["paths"]["templates"]),
        drafts=_resolve_path(project_root, raw["paths"]["drafts"]),
        published=_resolve_path(project_root, raw["paths"]["published"]),
        state=_resolve_path(project_root, raw["paths"]["state"]),
        voice_profiles=_resolve_path(project_root, raw["paths"]["voice_profiles"]),
    )

    article = ArticleConfig(**raw["article"])
    safety = SafetyConfig(banned_patterns=raw["safety"]["banned_patterns"])

    return Config(
        pipeline=pipeline,
        models=models,
        content_types=content_types,
        voice=voice,
        wechat=wechat,
        paths=paths,
        article=article,
        safety=safety,
        project_root=project_root,
    )


def get_deepseek_api_key() -> str:
    """获取 DeepSeek API 密钥。"""
    key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        raise RuntimeError("DEEPSEEK_API_KEY not set in .env")
    return key
