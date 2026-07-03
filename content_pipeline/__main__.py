"""Content Pipeline CLI 入口。

用法：
    python -m content_pipeline                     # 运行日更管线
    python -m content_pipeline --type fanfic       # 强制指定内容类型
    python -m content_pipeline --list-templates    # 列出所有选题模板
    python -m content_pipeline --list-drafts       # 列出本地草稿
    python -m content_pipeline --publish <draft>   # 发布指定草稿
"""

from __future__ import annotations

import argparse
import asyncio
import io
import sys
from pathlib import Path

# Fix GBK encoding issues on Windows
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from content_pipeline.config import load_config
from content_pipeline.orchestrator.daily_pipeline import DailyPipeline
from content_pipeline.sources.template_loader import list_by_type, load_templates
from content_pipeline.wechat.drafts import list_draft_files, read_draft


def cmd_run(args):
    """运行日更管线。"""
    config = load_config()
    pipeline = DailyPipeline(config)

    force_type = args.type if hasattr(args, "type") and args.type else None
    force_id = args.id if hasattr(args, "id") and args.id else None
    auto = args.auto if hasattr(args, "auto") and args.auto else False

    result = asyncio.run(
        pipeline.run(force_type=force_type, force_id=force_id, auto_publish=auto)
    )

    print()
    print("=" * 60)
    if result.success:
        print(f"[OK] 管线运行成功")
        print(f"   日期: {result.date}")
        print(f"   选题: {result.candidate_id}")
        print(f"   标题: {result.title}")
        print(f"   类型: {result.content_type}")
        print(f"   草稿: {result.draft_path}")
        if result.wechat_draft_id:
            print(f"   微信草稿 ID: {result.wechat_draft_id}")
        if result.published:
            print(f"   [*] 已发布")
        else:
            print(f"   [*] 已发布: 未自动发布（请在公众号后台审核）")
    else:
        print(f"[FAIL] 管线运行失败")
        print(f"   错误: {result.error}")
    print("=" * 60)


def cmd_list_templates(args):
    """列出所有选题模板。"""
    config = load_config()
    templates = load_templates(config.paths.templates)
    by_type = list_by_type(templates)

    print("\n=== 选题模板总览 ===\n")
    for content_type, candidates in sorted(by_type.items()):
        desc = config.content_types.descriptions.get(content_type, "")
        print(f"## {content_type} — {desc}")
        for t in candidates:
            used = f" [上次: {t.last_used}]" if t.last_used else " [未使用]"
            print(f"  - [{t.id}] {t.title}{used}")
        print()


def cmd_list_drafts(args):
    """列出本地草稿。"""
    config = load_config()
    files = list_draft_files(config.paths.drafts)

    if not files:
        print("[ ] 没有待审核的草稿")
        return

    print(f"\n--- 待审核草稿 ({len(files)} 篇) ---\n")
    for f in files:
        info = read_draft(f)
        print(f"  [{info.get('topic_id', '?')}] {info.get('title', '无标题')}")
        print(f"       类型: {info.get('content_type', '?')}  日期: {info.get('date', '?')}")
        print(f"       文件: {f}")
        print()


def cmd_publish(args):
    """发布指定草稿。"""
    draft_path = args.draft
    config = load_config()

    if not config.wechat.appid or not config.wechat.appsecret:
        print("[FAIL] 未配置微信公众号凭证（WECHAT_APPID / WECHAT_APPSECRET）")
        sys.exit(1)

    # 惰性导入 wechat 模块
    from content_pipeline.wechat.publisher import (
        create_client,
        create_draft,
        markdown_to_wechat_html,
        publish_draft,
    )

    info = read_draft(draft_path)
    title = info.get("title", "无标题")
    body = info.get("body", info.get("full_text", ""))

    client = create_client(config.wechat.appid, config.wechat.appsecret)
    html = markdown_to_wechat_html(body)

    # 先创建草稿
    draft_result = create_draft(client, title, html)
    if not draft_result.draft_id:
        print(f"[FAIL] Draft creation failed: {draft_result.error}")
        sys.exit(1)

    print(f"[OK] 草稿已创建: {draft_result.draft_id}")

    # 确认发布
    if args.yes or input(f"\n确认发布「{title}」？[y/N] ").strip().lower() == "y":
        pub_result = publish_draft(client, draft_result.draft_id)
        if pub_result.success:
            print(f"[OK] 已发布！publish_id: {pub_result.publish_id}")
        else:
            print(f"[FAIL] 发布失败: {pub_result.error}")
    else:
        print("已跳过发布（草稿已保存在公众号后台）")


def main():
    parser = argparse.ArgumentParser(
        description="Content Pipeline — 自动化微信公众号日更管线"
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # run
    run_parser = subparsers.add_parser("run", help="运行日更管线")
    run_parser.add_argument("--type", choices=[
        "math_rigorous", "math_casual", "fanfic", "brainstorm", "essay"
    ], help="强制指定内容类型")
    run_parser.add_argument("--id", help="强制指定模板ID（如 math_casual_04）")
    run_parser.add_argument("--auto", action="store_true", help="自动发布（默认仅草稿）")

    # list-templates
    subparsers.add_parser("list-templates", help="列出所有选题模板")

    # list-drafts
    subparsers.add_parser("list-drafts", help="列出本地草稿")

    # publish
    pub_parser = subparsers.add_parser("publish", help="发布指定草稿")
    pub_parser.add_argument("draft", help="草稿文件路径")
    pub_parser.add_argument("--yes", "-y", action="store_true", help="跳过确认")

    args = parser.parse_args()

    if args.command == "run" or args.command is None:
        cmd_run(args)
    elif args.command == "list-templates":
        cmd_list_templates(args)
    elif args.command == "list-drafts":
        cmd_list_drafts(args)
    elif args.command == "publish":
        cmd_publish(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
