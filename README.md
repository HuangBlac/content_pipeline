# Content Pipeline — 经历写作助手

不是日更机器人。你带来真实的经历和念头，管线帮你展开成公众号文章，推送到微信草稿箱待审核。

## 核心理念

> 写作是因为有人真的活过。宁缺毋滥。

## 快速开始

```bash
pip install -r requirements.txt

# 配置 .env
# DEEPSEEK_API_KEY=sk-xxx
# WECHAT_APPID=wx87328a2d93dc0c68
# WECHAT_APPSECRET=xxx

# 列出选题模板
python -m content_pipeline list-templates

# 跑一篇
python -m content_pipeline run --id <template_id>

# 推送草稿到微信
python -m content_pipeline publish <draft_path> --yes
```

## 当前局限

- AI 预设的 20 个选题模板大部分不匹配用户真实兴趣——真正有用的选题来自用户输入
- Voice Profile 是指令驱动而非样本驱动——产出有时带塑料感
- 微信自动发布 API 被账号权限限制——需手动从草稿箱发布

## 内容类型

| 类型 | 前缀 | 说明 |
|------|------|------|
| `math_rigorous` | 【Mkdc】 | 降维不降准的数学科普 |
| `math_casual` | 无 | 项目经历、踩坑分享 |
| `fanfic` | 【二创】 | MyGO/BanG Dream 同人 |
| `brainstorm` | 【脑洞】 | 荒谬展开的脑洞 |
| `essay` | 无 | 随笔杂谈 |
