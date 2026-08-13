import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

import os
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

LLM_API_KEY = os.getenv("LLM_API_KEY")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL")

# 多个模型用英文逗号分隔；未配置时只开放默认模型。
LLM_MODELS = [
    model.strip()
    for model in os.getenv("LLM_MODELS", "").split(",")
    if model.strip()
]
if LLM_MODEL and LLM_MODEL not in LLM_MODELS:
    LLM_MODELS.insert(0, LLM_MODEL)

app = FastAPI(
    title="流式 ai 问答 demo",
    description="一个基于 fastapi 的流式 ai 问答 demo",
    version="1.0.0",
)

'''
前端要给后端什么
'''
class EchoRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=1000,
        description="用户输入的消息",
        )


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=1000,
        description="用户输入的消息",
    )
    # 不传时使用后端配置的默认模型。
    model: Optional[str] = Field(
        default=None,
        description="从后端模型白名单中选择的模型",
    )

'''
后端返回给前端，练习接口
'''
class EchoResponse(BaseModel):
    message: str 
    length: int

'''
后端返回给前端，真实接口
'''
class ChatResponse(BaseModel):
    answer: str


class ModelListResponse(BaseModel):
    models: list[str]
    default: Optional[str]


def resolve_model(requested_model: Optional[str]) -> str:
    """选择模型，并阻止前端使用白名单之外的模型。"""
    selected_model = requested_model or LLM_MODEL

    if not selected_model:
        raise HTTPException(
            status_code=500,
            detail="缺少 LLM_MODEL 配置",
        )

    if selected_model not in LLM_MODELS:
        raise HTTPException(
            status_code=400,
            detail="请求的模型不在允许列表中",
        )

    return selected_model

@app.get("/", include_in_schema=False)
async def index():
    return FileResponse("static/index.html")

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "message": "服务正常运行",  
        }


@app.get("/api/models", response_model=ModelListResponse)
async def list_models():
    """只向前端公开后端允许使用的模型名称，不公开密钥。"""
    return ModelListResponse(
        models=LLM_MODELS,
        default=LLM_MODEL,
    )
        
@app.post("/api/echo", response_model=EchoResponse)
async def echo(request: EchoRequest):
    return EchoResponse(
        message=request.message,
        length=len(request.message),
        )

def encode_sse(event: str, data: dict) -> str:
    """
    把字典 data 转成 JSON 字符串；
    ensure_ascii=False 保证中文不会变成转义字符。
    """
    json_data = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {json_data}\n\n"


async def fake_ai_stream(message: str) -> AsyncIterator[str]:
    segments = [
        "我收到了你的问题：",
        message,
        "。\n",
        "这是第一段回答。",
        "这是第二段回答。",
        "假流式输出完成。",
    ]

    for segment in segments:
        await asyncio.sleep(0.5)

        yield encode_sse(
            event="message",
            data={"content": segment},
        )

    yield encode_sse(
        event="done",
        data={},
    )


async def real_ai_stream(
    message: str,
    model: str,
) -> AsyncIterator[str]:
    """调用真实模型，并将增量内容转换成前端使用的 SSE 事件。"""
    request_body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "你是一个简洁、准确的 Python 编程助手。",
            },
            {
                "role": "user",
                "content": message,
            },
        ],
        # True 表示让模型持续返回增量内容，而不是等待完整答案。
        "stream": True,
    }

    try:
        timeout = httpx.Timeout(
            timeout=60.0,
            connect=10.0,
        )

        async with httpx.AsyncClient(timeout=timeout) as client:
            # client.stream 会保持连接，允许后端逐行读取模型响应。
            async with client.stream(
                method="POST",
                url=f"{LLM_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=request_body,
            ) as response:
                response.raise_for_status()

                async for line in response.aiter_lines():
                    # OpenAI 兼容流通常以 data: 开头，其他行直接跳过。
                    if not line.startswith("data:"):
                        continue

                    data_text = line[5:].strip()

                    # [DONE] 是模型服务的结束标记，不是 JSON。
                    if data_text == "[DONE]":
                        break

                    chunk = json.loads(data_text)
                    choices = chunk.get("choices") or []

                    if not choices:
                        continue

                    # delta.content 是本次新增文本，不是完整回答。
                    delta = choices[0].get("delta") or {}
                    content = delta.get("content")

                    if content:
                        yield encode_sse(
                            event="message",
                            data={"content": content},
                        )

        # 将模型厂商的 [DONE] 转换成我们统一的 done 事件。
        yield encode_sse(
            event="done",
            data={},
        )

    # 流开始后无法再可靠地修改 HTTP 状态码，所以发送 error 事件。
    except httpx.TimeoutException:
        yield encode_sse(
            event="error",
            data={"message": "模型响应超时"},
        )
    except httpx.HTTPStatusError as error:
        yield encode_sse(
            event="error",
            data={
                "message": (
                    "模型服务请求失败："
                    f"{error.response.status_code}"
                ),
            },
        )
    except httpx.RequestError:
        yield encode_sse(
            event="error",
            data={"message": "无法连接模型服务"},
        )
    except (
        json.JSONDecodeError,
        KeyError,
        IndexError,
        TypeError,
    ):
        yield encode_sse(
            event="error",
            data={"message": "模型流数据格式不正确"},
        )


@app.post("/api/chat/fake-stream")
async def fake_stream(request: EchoRequest):
    return StreamingResponse(
        fake_ai_stream(request.message),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    """检查模型配置，并把真实模型流转发给浏览器。"""
    # 在响应开始前检查配置，此时仍然可以返回明确的 HTTP 错误码。
    if not LLM_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="缺少 LLM_API_KEY 配置",
        )

    if not LLM_BASE_URL:
        raise HTTPException(
            status_code=500,
            detail="缺少 LLM_BASE_URL 配置",
        )

    selected_model = resolve_model(request.model)

    return StreamingResponse(
        real_ai_stream(
            message=request.message,
            model=selected_model,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if not LLM_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="缺少 LLM_API_KEY 配置",
        )

    if not LLM_BASE_URL:
        raise HTTPException(
            status_code=500,
            detail="缺少 LLM_BASE_URL 配置",
        )

    selected_model = resolve_model(request.model)

    request_body = {
        "model": selected_model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是一个简洁、准确的"
                    "Python 编程助手。"
                ),
            },
            {
                "role": "user",
                "content": request.message,
            },
        ],
        "stream": False,
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{LLM_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=request_body,
            )

            response.raise_for_status()

    except httpx.TimeoutException as error:
        raise HTTPException(
            status_code=504,
            detail="模型响应超时",
        ) from error

    except httpx.HTTPStatusError as error:
        upstream_status = error.response.status_code

        raise HTTPException(
            status_code=502,
            detail=f"模型服务请求失败：{upstream_status}",
        ) from error

    except httpx.RequestError as error:
        raise HTTPException(
            status_code=502,
            detail="无法连接模型服务",
        ) from error

    try:
        result = response.json()
        answer = result["choices"][0]["message"]["content"]
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as error:
        raise HTTPException(
            status_code=502,
            detail="模型返回的数据格式不正确",
        ) from error

    if not answer:
        raise HTTPException(
            status_code=502,
            detail="模型没有返回回答内容",
        )

    return ChatResponse(answer=answer)
