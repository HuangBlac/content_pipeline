"""测试选题模板加载和轮换逻辑。"""

import sys
from pathlib import Path

import pytest

# 添加项目根目录到 path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from content_pipeline.sources.base import CONTENT_TYPES, TopicCandidate
from content_pipeline.sources.template_loader import (
    list_by_type,
    load_templates,
    select_topic,
)


@pytest.fixture
def template_path():
    return str(Path(__file__).resolve().parent.parent / "templates" / "topics.toml")


@pytest.fixture
def sample_templates():
    return [
        TopicCandidate(id="t1", content_type="math_rigorous", title="Title 1", prompt="P1", last_used=""),
        TopicCandidate(id="t2", content_type="math_rigorous", title="Title 2", prompt="P2", last_used="2026-07-01"),
        TopicCandidate(id="t3", content_type="fanfic", title="Title 3", prompt="P3", last_used=""),
        TopicCandidate(id="t4", content_type="essay", title="Title 4", prompt="P4", last_used="2026-07-02"),
    ]


def test_load_templates(template_path):
    """验证 TOML 文件能正确加载。"""
    templates = load_templates(template_path)
    assert len(templates) >= 20, f"需要至少20个模板，实际: {len(templates)}"

    # 验证每个模板都有必要字段
    for t in templates:
        assert t.id, f"模板缺少 id"
        assert t.content_type in CONTENT_TYPES, f"未知 content_type: {t.content_type}"
        assert t.title, f"模板 {t.id} 缺少 title"
        assert t.prompt, f"模板 {t.id} 缺少 prompt"

    # 验证5种类型都有模板
    by_type = list_by_type(templates)
    for ct in CONTENT_TYPES:
        assert ct in by_type, f"缺少 content_type: {ct}"
        assert len(by_type[ct]) >= 4, f"{ct} 至少需要4个模板，实际: {len(by_type[ct])}"


def test_load_templates_by_type(template_path):
    """验证按类型分组。"""
    templates = load_templates(template_path)
    by_type = list_by_type(templates)

    for ct, candidates in by_type.items():
        for c in candidates:
            assert c.content_type == ct


def test_select_topic_prefers_unused(sample_templates):
    """优先选择从未使用的模板。"""
    weights = {"math_rigorous": 0.5, "fanfic": 0.3, "essay": 0.2}

    # 强制 math_rigorous，应选 t1（从未使用）而非 t2
    result = select_topic(sample_templates, weights, force_type="math_rigorous")
    assert result.id == "t1"


def test_select_topic_fallback_to_oldest(sample_templates):
    """如果该类型全部用过，选最早使用的。"""
    used_templates = [
        TopicCandidate(id="a1", content_type="fanfic", title="T", prompt="P", last_used="2026-07-01"),
        TopicCandidate(id="a2", content_type="fanfic", title="T", prompt="P", last_used="2026-06-01"),
    ]
    weights = {"fanfic": 1.0}
    result = select_topic(used_templates, weights, force_type="fanfic")
    assert result.id == "a2"  # 更早使用 → 优先


def test_select_topic_empty_raises():
    """空模板列表抛出 ValueError。"""
    with pytest.raises(ValueError):
        select_topic([], {"essay": 1.0})


def test_topic_candidate_invalid_type():
    """非法 content_type 抛出 ValueError。"""
    with pytest.raises(ValueError):
        TopicCandidate(id="bad", content_type="invalid", title="T", prompt="P")
