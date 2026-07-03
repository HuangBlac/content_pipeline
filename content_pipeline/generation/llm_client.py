"""DeepSeek API 客户端封装。

提供统一的 LLM 调用接口，支持 flash/pro 模型切换。
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import httpx


DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
DEFAULT_MAX_TOKENS = 4096


@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    usage_tokens: int


async def chat_completion(
    *,
    messages: list[dict[str, str]],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    api_key: str | None = None,
) -> LLMResponse:
    """调用 DeepSeek Chat API。

    Args:
        messages: 消息列表 [{"role": "system"|"user"|"assistant", "content": "..."}]
        model: 模型名称，默认 deepseek-chat
        temperature: 温度参数 (0~2)
        max_tokens: 最大输出 token 数
        api_key: API 密钥，默认从环境变量 DEEPSEEK_API_KEY 读取

    Returns:
        LLMResponse 包含回复内容和 token 用量。

    Raises:
        httpx.HTTPError: API 调用失败
        RuntimeError: API 返回错误
    """
    if api_key is None:
        api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY not set")

    url = f"{DEEPSEEK_BASE_URL}/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(url, json=payload, headers=headers)

    if response.status_code != 200:
        raise RuntimeError(f"DeepSeek API error ({response.status_code}): {response.text}")

    data = response.json()
    choice = data["choices"][0]
    content = choice["message"]["content"]
    usage = data.get("usage", {})

    return LLMResponse(
        content=content,
        model=data.get("model", model),
        usage_tokens=usage.get("total_tokens", 0),
    )


def chat_completion_sync(
    *,
    messages: list[dict[str, str]],
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    api_key: str | None = None,
) -> LLMResponse:
    """同步版本的 chat_completion（用于简单场景）。"""
    import asyncio

    return asyncio.run(
        chat_completion(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=api_key,
        )
    )
