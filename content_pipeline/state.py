"""状态持久化模块。

使用 JSON 文件保存管线运行状态，支持崩溃恢复。
所有状态操作用不可变方式（读返回新对象，写创建新文件）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class PipelineState:
    """不可变的管线状态快照。"""

    date: str = ""  # YYYY-MM-DD
    current_step: str = ""  # 当前步骤名
    completed_steps: list[str] = field(default_factory=list)
    candidate_id: str = ""
    candidate_title: str = ""
    content_type: str = ""
    draft_path: str = ""
    draft_id: str = ""  # 微信草稿ID
    validation_score: int = 0
    codex_rounds: int = 0
    codex_verdict: str = ""  # APPROVED / REVISE
    error: str = ""
    updated_at: str = ""


def now_iso() -> str:
    """返回当前 ISO 时间字符串。"""
    return datetime.now().isoformat()


def create_new_state(date: str) -> PipelineState:
    """创建新的空状态。"""
    return PipelineState(
        date=date,
        current_step="init",
        updated_at=now_iso(),
    )


def update_state(
    old: PipelineState,
    *,
    current_step: str | None = None,
    completed_step: str | None = None,
    candidate_id: str | None = None,
    candidate_title: str | None = None,
    content_type: str | None = None,
    draft_path: str | None = None,
    draft_id: str | None = None,
    validation_score: int | None = None,
    codex_rounds: int | None = None,
    codex_verdict: str | None = None,
    error: str | None = None,
) -> PipelineState:
    """返回新状态对象（不可变更新）。

    每个参数为 None 表示保持旧值不变。
    """
    completed = list(old.completed_steps)
    if completed_step is not None and completed_step not in completed:
        completed.append(completed_step)

    return PipelineState(
        date=old.date,
        current_step=current_step if current_step is not None else old.current_step,
        completed_steps=completed,
        candidate_id=candidate_id if candidate_id is not None else old.candidate_id,
        candidate_title=candidate_title if candidate_title is not None else old.candidate_title,
        content_type=content_type if content_type is not None else old.content_type,
        draft_path=draft_path if draft_path is not None else old.draft_path,
        draft_id=draft_id if draft_id is not None else old.draft_id,
        validation_score=validation_score if validation_score is not None else old.validation_score,
        codex_rounds=codex_rounds if codex_rounds is not None else old.codex_rounds,
        codex_verdict=codex_verdict if codex_verdict is not None else old.codex_verdict,
        error=error if error is not None else old.error,
        updated_at=now_iso(),
    )


def save_state(state: PipelineState, state_dir: str) -> Path:
    """将状态保存为 JSON 文件。

    Returns:
        保存的文件路径。
    """
    dir_path = Path(state_dir)
    dir_path.mkdir(parents=True, exist_ok=True)

    filepath = dir_path / "session.json"
    data = {
        "date": state.date,
        "current_step": state.current_step,
        "completed_steps": state.completed_steps,
        "candidate_id": state.candidate_id,
        "candidate_title": state.candidate_title,
        "content_type": state.content_type,
        "draft_path": state.draft_path,
        "draft_id": state.draft_id,
        "validation_score": state.validation_score,
        "codex_rounds": state.codex_rounds,
        "codex_verdict": state.codex_verdict,
        "error": state.error,
        "updated_at": state.updated_at,
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    return filepath


def load_state(state_dir: str) -> PipelineState | None:
    """从 JSON 文件加载状态。

    Returns:
        PipelineState 或 None（如果文件不存在）。
    """
    filepath = Path(state_dir) / "session.json"
    if not filepath.exists():
        return None

    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)

    return PipelineState(
        date=data.get("date", ""),
        current_step=data.get("current_step", ""),
        completed_steps=data.get("completed_steps", []),
        candidate_id=data.get("candidate_id", ""),
        candidate_title=data.get("candidate_title", ""),
        content_type=data.get("content_type", ""),
        draft_path=data.get("draft_path", ""),
        draft_id=data.get("draft_id", ""),
        validation_score=data.get("validation_score", 0),
        codex_rounds=data.get("codex_rounds", 0),
        codex_verdict=data.get("codex_verdict", ""),
        error=data.get("error", ""),
        updated_at=data.get("updated_at", ""),
    )
