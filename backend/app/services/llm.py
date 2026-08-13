from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from app.core.config import settings
from app.core.exceptions import LLMServiceError
from app.schemas.chat import ConversationProfile, UserPreferences
from app.services.prompting import build_system_prompt


def build_request_body(
    message: str,
    model: str,
    stream: bool,
    preferences: UserPreferences | None = None,
    profile: ConversationProfile | None = None,
    context_messages: list[dict[str, str]] | None = None,
) -> dict:
    resolved_preferences = preferences or UserPreferences()
    messages = [
        {
            "role": "system",
            "content": build_system_prompt(message, resolved_preferences, profile),
        }
    ]
    if context_messages:
        messages.extend(
            {"role": item["role"], "content": item["content"]}
            for item in context_messages
            if item.get("role") in {"user", "assistant"} and item.get("content")
        )
    if not messages or messages[-1].get("role") != "user" or messages[-1].get("content") != message:
        messages.append({"role": "user", "content": message})
    return {
        "model": model,
        "messages": messages,
        "stream": stream,
    }


def request_headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.api_key}",
        "Content-Type": "application/json",
    }


async def complete(
    message: str,
    model: str,
    preferences: UserPreferences | None = None,
    profile: ConversationProfile | None = None,
    context_messages: list[dict[str, str]] | None = None,
) -> str:
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.base_url}/chat/completions",
                headers=request_headers(),
                json=build_request_body(
                    message,
                    model,
                    stream=False,
                    preferences=preferences,
                    profile=profile,
                    context_messages=context_messages,
                ),
            )
            response.raise_for_status()

        result = response.json()
        answer = result["choices"][0]["message"]["content"]
        if not answer:
            raise LLMServiceError("模型没有返回回答内容")
        return answer
    except httpx.TimeoutException as error:
        raise LLMServiceError("模型响应超时") from error
    except httpx.HTTPStatusError as error:
        raise LLMServiceError(
            f"模型服务请求失败：{error.response.status_code}"
        ) from error
    except httpx.RequestError as error:
        raise LLMServiceError("无法连接模型服务") from error
    except (ValueError, KeyError, IndexError, TypeError) as error:
        raise LLMServiceError("模型返回的数据格式不正确") from error


async def stream_completion(
    message: str,
    model: str,
    preferences: UserPreferences | None = None,
    profile: ConversationProfile | None = None,
    context_messages: list[dict[str, str]] | None = None,
) -> AsyncIterator[str]:
    timeout = httpx.Timeout(timeout=60.0, connect=10.0)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                method="POST",
                url=f"{settings.base_url}/chat/completions",
                headers=request_headers(),
                json=build_request_body(
                    message,
                    model,
                    stream=True,
                    preferences=preferences,
                    profile=profile,
                    context_messages=context_messages,
                ),
            ) as response:
                response.raise_for_status()

                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue

                    data_text = line[5:].strip()
                    if data_text == "[DONE]":
                        break

                    chunk = json.loads(data_text)
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue

                    delta = choices[0].get("delta") or {}
                    content = delta.get("content")
                    if content:
                        yield content
    except httpx.TimeoutException as error:
        raise LLMServiceError("模型响应超时") from error
    except httpx.HTTPStatusError as error:
        raise LLMServiceError(
            f"模型服务请求失败：{error.response.status_code}"
        ) from error
    except httpx.RequestError as error:
        raise LLMServiceError("无法连接模型服务") from error
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
        raise LLMServiceError("模型流数据格式不正确") from error
