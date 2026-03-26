---
name: pwc-llm
description: "PwC 내부 GenAI Gateway를 통해 LLM을 호출하는 클라이언트 스킬. Anthropic Claude (bedrock.anthropic.claude-sonnet-4-6)를 Responses API로 호출. 텍스트/JSON 응답, 자동 재시도, 응답 파싱 기능 포함. LLM 호출, AI 응답, GenAI Gateway 연동 시 사용."
---

# PwC GenAI Gateway Client

## Overview

PwC 내부 GenAI Gateway를 통해 LLM을 호출하는 비동기 클라이언트.
직접 Anthropic SDK를 사용하지 않고, 반드시 이 Gateway를 경유한다.

## 엔드포인트 정보

| 항목 | 값 |
|------|-----|
| Base URL | `https://genai-sharedservice-americas.pwcinternal.com` |
| API Path | `/v1/responses` |
| Auth | `Authorization: Bearer {PwC_LLM_API_KEY}` |
| 모델 | `bedrock.anthropic.claude-sonnet-4-6` |

## 환경 변수

```env
GENAI_BASE_URL=https://genai-sharedservice-americas.pwcinternal.com
PwC_LLM_API_KEY=your-api-key-here
PwC_LLM_MODEL=bedrock.anthropic.claude-sonnet-4-6
```

## 요청 형식

```python
POST {base_url}/v1/responses

{
    "model": "bedrock.anthropic.claude-sonnet-4-6",
    "input": [
        {"role": "system", "content": "시스템 프롬프트"},
        {"role": "user", "content": "사용자 메시지"}
    ],
    "temperature": 0.1,
    "max_tokens": 4096
}
```

## 응답 형식 (2가지 호환)

### Format A: Responses API (주)
```json
{
    "output": [
        {
            "type": "message",
            "content": [{"type": "output_text", "text": "응답 텍스트"}]
        }
    ]
}
```
추출: `data["output"][0]["content"][0]["text"]`

### Format B: Chat Completions (대체)
```json
{
    "choices": [{"message": {"content": "응답 텍스트"}}]
}
```
추출: `data["choices"][0]["message"]["content"]`

## GenAIClient 구현 (backend/utils/genai_client.py)

```python
class GenAIClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 120.0):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.client = httpx.AsyncClient(timeout=timeout)

    async def complete(
        self, system_prompt: str, user_prompt: str,
        temperature: float = 0.1, max_tokens: int = 4096,
    ) -> str:
        """LLM 호출 + 3회 자동 재시도 (exponential backoff)."""
        # Responses API + Chat Completions 양쪽 형식 호환

    async def complete_json(
        self, system_prompt: str, user_prompt: str, **kwargs
    ) -> dict:
        """JSON 응답 요청 + 자동 파싱 + 코드 펜스 제거 + 3회 재시도."""

    async def close(self):
        await self.client.aclose()
```

## 사용 예시

### 텍스트 응답
```python
client = GenAIClient(
    base_url=settings.GENAI_BASE_URL,
    api_key=settings.GENAI_API_KEY,
    model=settings.GENAI_MODEL,
)
result = await client.complete(
    system_prompt="당신은 세무 전문가입니다.",
    user_prompt="이 계약서의 거래 유형을 분류하세요.",
    temperature=0.1,
)
```

### JSON 응답
```python
data = await client.complete_json(
    system_prompt="JSON으로만 응답하세요.",
    user_prompt="다음 조항을 분석하세요: ...",
)
```

### FastAPI 통합
```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await client.close()

app = FastAPI(lifespan=lifespan)
```

## 설정 (pydantic-settings)

```python
from pydantic import Field
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GENAI_BASE_URL: str = "https://genai-sharedservice-americas.pwcinternal.com"
    GENAI_API_KEY: str = Field(default="", validation_alias="PwC_LLM_API_KEY")
    GENAI_MODEL: str = Field(
        default="bedrock.anthropic.claude-sonnet-4-6",
        validation_alias="PwC_LLM_MODEL",
    )
    model_config = {"env_file": ".env", "extra": "ignore"}
```

## temperature 권장

| 용도 | temperature |
|------|-------------|
| 세무 판정 (분류/검토) | 0.1 |
| 데이터 분석/요약 | 0.2~0.3 |
| 보고서 문장 생성 | 0.3~0.5 |

## 에러 처리

- 3회 자동 재시도 + exponential backoff (2초, 4초, 6초)
- 401: API 키 만료 → `.env` 확인
- 429: Rate limit → `asyncio.Semaphore` 동시성 제한
- 504: 타임아웃 → `max_tokens` 줄이거나 프롬프트 분할
- JSON 파싱 실패 → `_extract_json()` 코드 펜스 자동 제거

## 동시성 제어

```python
semaphore = asyncio.Semaphore(10)  # 최대 10개 동시 호출

async def rate_limited_call(prompt):
    async with semaphore:
        return await client.complete(system_prompt="...", user_prompt=prompt)
```

## 중요 원칙

- **직접 Anthropic SDK (`anthropic` 패키지) 사용 금지**
- 모든 LLM 호출은 반드시 `GenAIClient`를 통해 PwC Gateway 경유
- 상세 API 문서: `docs/pwc_llm_api.md` 참조
