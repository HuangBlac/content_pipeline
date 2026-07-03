# CLAUDE.md

Content Pipeline — 经历写作助手。不是日更机器人。

## 核心理念

"写作是因为有人真的活过。" 管线不负责选题——用户带来真实的经历、观察、念头。管线负责塑形、展开、推送到微信草稿箱。宁缺毋滥。

## 技术栈

Python 3.12 + httpx + requests + DeepSeek API。微信发布用原始 API（已移除 wechatpy 依赖）。

## 项目位置

`~/Projects/AI/content_pipeline/`

## 当前状态 (2026-07-03)

| 功能 | 状态 |
|------|------|
| 模板选题系统 | 可用，但 20 个 AI 预设选题大部分不匹配用户真实兴趣 |
| 两阶段生成（大纲→全文） | 可用 |
| 质量校验（正则+LLM） | 可用 |
| 微信草稿创建 | **已验证通过** |
| 微信自动发布 | **被拒**（errcode=48001，账号类型不支持的 API） |
| Voice Profile | **需重做**——当前是指令驱动的"说明书"，需改为 sample-driven |

## 已知问题

1. **Voice Profile 是错的**：管线 prompt 把 7 个声音装置当 checklist 塞给模型，模型逐条执行，产出像在完成作业。正确做法是提供用户真实写作样本，让模型从样本中自然习得声音模式。
2. **选题不能 AI 拍板**：20 个模板全是 AI 脑补的，用户不会写 G(64) vs 宇宙质量这种东西。
3. **微信标题限制 30 字节**：中文约 10 字，`create_draft` 已做自动截断。
4. **不需日更**：用户标准是宁缺毋滥。管线的正确使用方式是「有东西想说时才用」。

## 常用命令

```bash
python -m content_pipeline run [--type <type>] [--id <template_id>]
python -m content_pipeline list-templates
python -m content_pipeline list-drafts
python -m content_pipeline publish <draft_path> [--yes]
pytest tests/ -v
```

## 声音档案

- `voice_profiles/brand-voice-profile.md` — 4寄存器系统 (A黄声/B冷声/C体声/D网声)
- `voice_profiles/brand-voice-samples.md` — 寄存器示例
- `voice_profiles/user_voice_profile.md` — 7核心装置写作指纹

## 下一步（如要拾起这个项目）

1. 用 brand-voice skill 重新跑一份针对公众号场景的 Voice Profile（sample-driven）
2. 用用户提供的真实样本替换 `voice/profile.py` 中的 prompt
3. 把选题源改为「用户输入经历 + 选择内容类型」，而非模板随机轮换
4. 发文流程：草稿箱 → 用户审核 → 手动发布（放弃自动发布 API）
