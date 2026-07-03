"""日更管线编排器。

将选题 → 研究 → 生成 → 校验 → Codex审查 → 保存 → 微信草稿串联为单次执行。
每步完成后写检查点，支持崩溃恢复。
"""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field
from datetime import datetime

from content_pipeline.config import Config
from content_pipeline.generation.article import (
    ArticleDraft,
    run_generation_pipeline,
    save_draft_to_file,
)
from content_pipeline.generation.codex_review import save_review_prompt
from content_pipeline.generation.validator import full_validation
from content_pipeline.research.web_search import gather_research
from content_pipeline.research.aggregator import aggregate_research
from content_pipeline.sources.base import ResearchBrief, TopicCandidate, ValidationResult
from content_pipeline.sources.template_loader import (
    load_templates,
    mark_used,
    select_topic,
)
from content_pipeline.state import (
    PipelineState,
    create_new_state,
    load_state,
    save_state,
    update_state,
)
# WeChat imports are deferred for non-publishing operations
# (template listing, draft management, etc. don't need WeChat API)


@dataclass(frozen=True)
class RunResult:
    """一次管线运行的结果。"""

    success: bool
    date: str
    candidate_id: str
    title: str
    content_type: str
    draft_path: str
    wechat_draft_id: str
    published: bool
    error: str


class DailyPipeline:
    """日更管线运行器。

    用法：
        pipeline = DailyPipeline(config)
        result = await pipeline.run()
    """

    def __init__(self, config: Config):
        self._config = config

    async def run(
        self,
        *,
        force_type: str | None = None,
        force_id: str | None = None,
        auto_publish: bool = False,
    ) -> RunResult:
        """运行完整管线。

        Args:
            force_type: 强制指定内容类型（可选）
            force_id: 强制指定模板ID（可选，优先级高于force_type）
            auto_publish: 是否自动发布（默认 False，仅创建草稿）

        Returns:
            RunResult。
        """
        today = datetime.now().strftime("%Y-%m-%d")

        # Step 0: 加载或创建状态
        state = load_state(self._config.paths.state)
        if state is None or state.date != today:
            state = create_new_state(today)
        elif state.error:
            # 上一次运行有错误 → 恢复
            pass

        state = update_state(state, current_step="selecting_topic")
        save_state(state, self._config.paths.state)

        try:
            # Step 1: 选题
            templates = load_templates(self._config.paths.templates)

            if force_id:
                # 按 ID 精确匹配模板
                matches = [t for t in templates if t.id == force_id]
                if not matches:
                    raise ValueError(f"Template not found: {force_id}")
                candidate = matches[0]
            else:
                candidate = select_topic(
                    templates,
                    self._config.content_types.weights,
                    force_type=force_type,
                )

            state = update_state(
                state,
                current_step="researching",
                completed_step="selecting_topic",
                candidate_id=candidate.id,
                candidate_title=candidate.title,
                content_type=candidate.content_type,
            )
            save_state(state, self._config.paths.state)

            # 标记模板已使用
            mark_used(self._config.paths.templates, candidate.id)

            # Step 2: 研究
            research = await gather_research(candidate, self._config)
            research_notes = await aggregate_research(candidate, research, self._config)

            state = update_state(
                state,
                current_step="generating",
                completed_step="researching",
            )
            save_state(state, self._config.paths.state)

            # Step 3: 两阶段生成
            draft = await run_generation_pipeline(
                topic=candidate,
                config=self._config,
                research_notes=research_notes,
            )

            state = update_state(
                state,
                current_step="validating",
                completed_step="generating",
            )
            save_state(state, self._config.paths.state)

            # Step 4: 质量校验
            validation = await full_validation(
                text=draft.full_text,
                content_type=candidate.content_type,
                config=self._config,
            )

            state = update_state(
                state,
                current_step="validating",
                validation_score=validation.llm_score,
            )

            # 不通过 → 重试（提高温度，max 2次）
            retry_count = 0
            current_draft = draft
            current_temp = self._config.models.article_temperature

            while not validation.passed and retry_count < self._config.models.max_retries:
                retry_count += 1
                current_temp += 0.1  # 温度递增

                from content_pipeline.generation.article import generate_article

                new_body = await generate_article(
                    topic=candidate,
                    outline=current_draft.outline,
                    config=self._config,
                    research_notes=research_notes,
                    temperature_override=current_temp,
                )

                new_full = f"# {candidate.title}\n\n{new_body}"
                current_draft = ArticleDraft(
                    topic_id=candidate.id,
                    content_type=candidate.content_type,
                    title=candidate.title,
                    outline=current_draft.outline,
                    body=new_body,
                    full_text=new_full,
                    model_used_outline=current_draft.model_used_outline,
                    model_used_article=current_draft.model_used_article,
                )

                validation = await full_validation(
                    text=new_full,
                    content_type=candidate.content_type,
                    config=self._config,
                )

            state = update_state(
                state,
                current_step="saving_draft",
                completed_step="validating",
                validation_score=validation.llm_score,
            )
            save_state(state, self._config.paths.state)

            # Step 5: 保存草稿 + Codex review 提示
            draft_path = save_draft_to_file(current_draft, self._config.paths.drafts)
            save_review_prompt(current_draft, self._config.paths.drafts)

            state = update_state(
                state,
                current_step="publishing",
                completed_step="saving_draft",
                draft_path=draft_path,
            )
            save_state(state, self._config.paths.state)

            # Step 6: 微信公众号草稿（如果凭证配置了）
            wechat_draft_id = ""
            published = False

            if self._config.wechat.appid and self._config.wechat.appsecret:
                try:
                    # 惰性导入——只在需要微信时才加载 publisher
                    from content_pipeline.wechat.publisher import (  # noqa: F811
                        create_client,
                        create_draft,
                        markdown_to_wechat_html,
                        publish_draft,
                    )

                    client = create_client(
                        self._config.wechat.appid,
                        self._config.wechat.appsecret,
                    )
                    html_content = markdown_to_wechat_html(current_draft.body)
                    draft_result = create_draft(
                        client=client,
                        title=current_draft.title,
                        content=html_content,
                    )
                    wechat_draft_id = draft_result.draft_id

                    if auto_publish and wechat_draft_id:
                        pub_result = publish_draft(client, wechat_draft_id)
                        published = pub_result.success
                except Exception as e:
                    state = update_state(state, error=f"WeChat error: {e}")
            else:
                # 没有微信凭证 → 仅本地草稿
                pass

            if published:
                from content_pipeline.wechat.drafts import (  # noqa: F811
                    PublishedRecord,
                    save_published_record,
                )
                save_published_record(
                    PublishedRecord(
                        date=today,
                        topic_id=candidate.id,
                        title=candidate.title,
                        content_type=candidate.content_type,
                        publish_id=wechat_draft_id,
                        published_at=datetime.now().isoformat(),
                    ),
                    self._config.paths.published,
                )

            state = update_state(
                state,
                current_step="done",
                completed_step="publishing",
                draft_id=wechat_draft_id,
            )
            save_state(state, self._config.paths.state)

            return RunResult(
                success=True,
                date=today,
                candidate_id=candidate.id,
                title=candidate.title,
                content_type=candidate.content_type,
                draft_path=draft_path,
                wechat_draft_id=wechat_draft_id,
                published=published,
                error="",
            )

        except Exception as e:
            state = update_state(state, error=str(e))
            save_state(state, self._config.paths.state)

            return RunResult(
                success=False,
                date=today,
                candidate_id=state.candidate_id,
                title=state.candidate_title,
                content_type=state.content_type,
                draft_path="",
                wechat_draft_id="",
                published=False,
                error=str(e),
            )
