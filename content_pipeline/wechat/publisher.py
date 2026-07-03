"""微信公众号发布模块。

使用 wechatpy 管理 access_token，httpx 调用微信原始 API：
- 创建草稿：POST /cgi-bin/draft/add
- 发布草稿：POST /cgi-bin/freepublish/submit
- 查询草稿：POST /cgi-bin/draft/batchget

微信 API 文档：
- https://developers.weixin.qq.com/doc/offiaccount/Draft_Box/Add_draft.html
- https://developers.weixin.qq.com/doc/offiaccount/Publish/Publish.html
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import requests
from dataclasses import dataclass


@dataclass(frozen=True)
class WxClient:
    """轻量级微信客户端，仅存储 appid 和 secret。"""
    appid: str
    secret: str


@dataclass(frozen=True)
class DraftResult:
    """微信草稿创建结果。"""

    draft_id: str           # 微信侧草稿 media_id
    title: str
    created: bool
    error: str = ""


@dataclass(frozen=True)
class PublishResult:
    """发布结果。"""

    success: bool
    publish_id: str = ""
    msg_id: str = ""
    error: str = ""


WECHAT_API_BASE = "https://api.weixin.qq.com"


def create_client(appid: str, appsecret: str) -> WxClient:
    """创建微信客户端。

    Raises:
        ValueError: 如果 appid 或 appsecret 为空。
    """
    if not appid or not appsecret:
        raise ValueError("WECHAT_APPID 和 WECHAT_APPSECRET 不能为空")
    return WxClient(appid=appid, secret=appsecret)


def _get_access_token(client: WxClient) -> str:
    """获取 access_token。"""
    url = f"{WECHAT_API_BASE}/cgi-bin/token"
    params = {
        "grant_type": "client_credential",
        "appid": client.appid,
        "secret": client.secret,
    }
    response = requests.get(url, params=params, timeout=15.0)
    data = response.json()
    if "access_token" in data:
        return data["access_token"]
    raise RuntimeError(f"Failed to get access_token: {data.get('errmsg', 'unknown')}")


def _make_default_cover_png() -> bytes:
    """生成默认封面 PNG（深蓝紫色渐变，300x200）。"""
    import struct
    import zlib

    width, height = 300, 200
    raw = b""
    for y in range(height):
        raw += b"\x00"
        for x in range(width):
            r = 40 + (x * 30) // width
            g = 40 + (y * 30) // height
            b = 80 + ((x + y) * 30) // (width + height)
            raw += bytes([r, g, b])

    def _chunk(typ: bytes, data: bytes) -> bytes:
        c = typ + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def _get_or_upload_default_cover(client: WxClient, token: str) -> str:
    """上传默认封面图，返回 media_id。"""
    png_data = _make_default_cover_png()
    url = f"{WECHAT_API_BASE}/cgi-bin/material/add_material?access_token={token}&type=image"

    try:
        response = requests.post(
            url,
            files={"media": ("cover.png", png_data, "image/png")},
            timeout=30.0,
        )
        data = response.json()
        if "media_id" in data:
            return data["media_id"]
        return ""
    except Exception:
        return ""


def create_draft(
    client: WxClient,
    title: str,
    content: str,
    *,
    thumb_media_id: str = "",
    need_open_comment: int = 0,
    only_fans_can_comment: int = 0,
) -> DraftResult:
    """创建微信公众号草稿。

    直接调用微信原始 API POST /cgi-bin/draft/add。

    Args:
        client: wechatpy 客户端
        title: 文章标题
        content: 文章正文（HTML）
        thumb_media_id: 封面素材 media_id。如果为空，自动上传默认封面。
        need_open_comment: 是否开启留言（0/1）
        only_fans_can_comment: 是否仅粉丝可留言（0/1）

    Returns:
        DraftResult。
    """
    try:
        token = _get_access_token(client)
    except Exception as e:
        return DraftResult(draft_id="", title=title, created=False, error=f"token: {e}")

    # 微信草稿标题实测限制：约 30 字节（UTF-8）。保守截断到 24 字节 + … (3 字节) = 27。
    title_bytes = title.encode("utf-8")
    TITLE_MAX = 24
    if len(title_bytes) > TITLE_MAX:
        suffix = "..."
        max_content = TITLE_MAX - len(suffix.encode("utf-8"))
        truncated = b""
        for ch in title:
            ch_bytes = ch.encode("utf-8")
            if len(truncated + ch_bytes) > max_content:
                break
            truncated += ch_bytes
        title = truncated.decode("utf-8") + suffix

    # 如果没有提供封面，自动上传默认封面
    if not thumb_media_id:
        thumb_media_id = _get_or_upload_default_cover(client, token)

    url = f"{WECHAT_API_BASE}/cgi-bin/draft/add"
    payload = {
        "articles": [
            {
                "title": title,
                "content": content,
                "thumb_media_id": thumb_media_id,
                "need_open_comment": need_open_comment,
                "only_fans_can_comment": only_fans_can_comment,
            }
        ]
    }

    try:
        response = requests.post(
            url,
            params={"access_token": token},
            json=payload,
            timeout=30.0,
        )
        data = response.json()

        if "media_id" in data:
            return DraftResult(
                draft_id=data["media_id"],
                title=title,
                created=True,
            )
        else:
            errcode = data.get("errcode", -1)
            errmsg = data.get("errmsg", "unknown error")
            return DraftResult(
                draft_id="",
                title=title,
                created=False,
                error=f"errcode={errcode}: {errmsg}",
            )
    except Exception as e:
        return DraftResult(draft_id="", title=title, created=False, error=str(e))


def publish_draft(client: WxClient, media_id: str) -> PublishResult:
    """发布草稿（通过「发布」能力，非群发）。

    调用 POST /cgi-bin/freepublish/submit。

    Args:
        client: wechatpy 客户端
        media_id: 草稿的 media_id

    Returns:
        PublishResult。
    """
    try:
        token = _get_access_token(client)
    except Exception as e:
        return PublishResult(success=False, error=f"token: {e}")

    url = f"{WECHAT_API_BASE}/cgi-bin/freepublish/submit"
    payload = {"media_id": media_id}

    try:
        response = requests.post(
            url,
            params={"access_token": token},
            json=payload,
            timeout=30.0,
        )
        data = response.json()

        if "publish_id" in data:
            return PublishResult(
                success=True,
                publish_id=str(data.get("publish_id", "")),
                msg_id=str(data.get("msg_data_id", "")),
            )
        else:
            errcode = data.get("errcode", -1)
            errmsg = data.get("errmsg", "unknown error")
            return PublishResult(success=False, error=f"errcode={errcode}: {errmsg}")
    except Exception as e:
        return PublishResult(success=False, error=str(e))


def list_drafts(
    client: WxClient,
    offset: int = 0,
    count: int = 20,
) -> list[dict]:
    """获取草稿列表。

    调用 POST /cgi-bin/draft/batchget。

    Args:
        client: wechatpy 客户端
        offset: 分页偏移
        count: 每页数量

    Returns:
        草稿列表。
    """
    try:
        token = _get_access_token(client)
    except Exception:
        return []

    url = f"{WECHAT_API_BASE}/cgi-bin/draft/batchget"
    payload = {"offset": offset, "count": min(count, 20), "no_content": 1}

    try:
        response = requests.post(
            url,
            params={"access_token": token},
            json=payload,
            timeout=30.0,
        )
        data = response.json()
        return data.get("item", [])
    except Exception:
        return []


def markdown_to_wechat_html(md_text: str) -> str:
    """将 Markdown 转换为微信兼容 HTML。

    微信公众号支持有限的 HTML 标签：
    <h2>/<h3>, <p>, <strong>, <em>, <br/>, <hr/>, <blockquote>, <code>, <pre>

    Args:
        md_text: Markdown 格式的文章

    Returns:
        微信兼容的 HTML 字符串。
    """
    html = md_text

    # 标题（从高到低处理避免嵌套）
    html = re.sub(r"^#### (.+)$", r"<h4>\1</h4>", html, flags=re.MULTILINE)
    html = re.sub(r"^### (.+)$", r"<h3>\1</h3>", html, flags=re.MULTILINE)
    html = re.sub(r"^## (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)
    html = re.sub(r"^# (.+)$", r"<h2>\1</h2>", html, flags=re.MULTILINE)

    # 粗体/斜体
    html = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", html)
    html = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html)
    html = re.sub(r"\*(.+?)\*", r"<em>\1</em>", html)

    # 行内代码
    html = re.sub(r"`([^`]+)`", r"<code>\1</code>", html)

    # 代码块（```...```）
    html = re.sub(r"```(\w+)?\n(.+?)```", r"<pre><code>\2</code></pre>", html, flags=re.DOTALL)

    # 水平线
    html = re.sub(r"^---$", r"<hr/>", html, flags=re.MULTILINE)

    # 段落（连续两个换行 → 段落分隔）
    paragraphs = html.split("\n\n")
    wrapped = []
    for p in paragraphs:
        p = p.strip()
        if not p:
            continue
        # 如果段落不是以 HTML 标签开头，加 <p>
        if not re.match(r"^<[hHpPdD].*>", p):
            p = f"<p>{p}</p>"
        wrapped.append(p)

    html = "\n".join(wrapped)

    # 剩余单换行 → <br/>
    html = html.replace("\n", "<br/>")

    return html
