"""PwC GenAI Gateway 비동기 클라이언트.

모든 LLM 호출은 이 클라이언트를 통해 PwC 내부 Gateway를 경유한다.
직접 Anthropic SDK 사용 금지.
"""

import asyncio
import json
import logging
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_DELAY = 2  # seconds


class GenAIClient:
    """PwC Internal GenAI Gateway 비동기 클라이언트."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.client = httpx.AsyncClient(timeout=timeout)

    # ── 기본 호출 ──

    async def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        """LLM 호출 + 자동 재시도 (3회, exponential backoff)."""
        user_content: str | list = user_prompt
        return await self._call_api(system_prompt, user_content, temperature, max_tokens)

    async def complete_with_images(
        self,
        system_prompt: str,
        text_prompt: str,
        images_b64: list[str],
        temperature: float = 0.1,
        max_tokens: int = 8192,
    ) -> str:
        """이미지 + 텍스트를 함께 보내는 Vision 호출."""
        # 멀티모달 content 블록 구성
        content_blocks: list[dict] = []
        for img_b64 in images_b64:
            content_blocks.append({
                "type": "input_image",
                "image_url": f"data:image/png;base64,{img_b64}",
            })
        content_blocks.append({"type": "input_text", "text": text_prompt})
        return await self._call_api(system_prompt, content_blocks, temperature, max_tokens)

    async def _call_api(
        self,
        system_prompt: str,
        user_content: str | list,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> str:
        """내부 API 호출 (텍스트/멀티모달 공통)."""
        last_error: Exception | None = None

        for attempt in range(MAX_RETRIES):
            try:
                response = await self.client.post(
                    f"{self.base_url}/v1/responses",
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {self.api_key}",
                    },
                    json={
                        "model": self.model,
                        "input": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_content},
                        ],
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    },
                )
                response.raise_for_status()
                data = response.json()

                # Responses API format
                try:
                    text = data["output"][0]["content"][0]["text"]
                except (KeyError, IndexError):
                    # Fallback: Chat Completions format
                    text = data["choices"][0]["message"]["content"]

                if not text or not text.strip():
                    raise ValueError("Empty response from GenAI Gateway")

                return text

            except (httpx.HTTPStatusError, httpx.RequestError, KeyError, ValueError) as e:
                last_error = e
                logger.warning(
                    "GenAI attempt %d/%d failed: %s", attempt + 1, MAX_RETRIES, e
                )
                if attempt < MAX_RETRIES - 1:
                    await asyncio.sleep(RETRY_DELAY * (attempt + 1))

        raise RuntimeError(
            f"GenAI request failed after {MAX_RETRIES} attempts: {last_error}"
        )

    # ── JSON 응답 호출 ──

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        images_b64: list[str] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any] | list:
        """JSON 응답 요청 + 자동 파싱. 이미지 첨부 가능. 파싱 실패 시 3회 재시도."""
        json_system = (
            system_prompt
            + "\n\nIMPORTANT: Respond ONLY with valid JSON. "
            "Do NOT include any explanation or markdown formatting. "
            "Output must start with { or [ and end with } or ]."
        )
        for json_attempt in range(3):
            if images_b64:
                raw = await self.complete_with_images(
                    system_prompt=json_system,
                    text_prompt=user_prompt,
                    images_b64=images_b64,
                    **kwargs,
                )
            else:
                raw = await self.complete(
                    system_prompt=json_system,
                    user_prompt=user_prompt,
                    **kwargs,
                )
            cleaned = _extract_json(raw)

            if not cleaned:
                logger.warning("JSON attempt %d/3: no JSON found", json_attempt + 1)
                if json_attempt < 2:
                    await asyncio.sleep(2 * (json_attempt + 1))
                    continue
                raise json.JSONDecodeError("No JSON object found", raw, 0)

            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                if json_attempt < 2:
                    logger.warning("JSON parse failed (attempt %d/3)", json_attempt + 1)
                    await asyncio.sleep(2 * (json_attempt + 1))
                else:
                    raise

        raise RuntimeError("complete_json exhausted retries")

    async def close(self) -> None:
        """HTTP 클라이언트 종료."""
        await self.client.aclose()


def _extract_json(raw: str) -> str:
    """LLM 응답에서 JSON 객체/배열 추출.

    처리하는 형식:
    - 순수 JSON: {"key": ...} 또는 [...]
    - 코드 펜스: ```json\n{...}\n```
    - 전후 텍스트: "Here is the result:\n{...}\nHope this helps"
    """
    text = raw.strip()

    # 1. ```json ... ``` 코드 펜스 제거
    if "```" in text:
        fence_match = re.search(r"```(?:json)?\s*\n?([\s\S]*?)```", text)
        if fence_match:
            text = fence_match.group(1).strip()

    # 2. 이미 { 또는 [ 로 시작하면 바로 반환
    if text.startswith(("{", "[")):
        return text

    # 3. 첫 번째 { 또는 [ 를 찾아 대응하는 닫는 괄호 매칭
    first_brace = -1
    open_char = ""
    close_char = ""
    for i, ch in enumerate(text):
        if ch in ("{", "["):
            first_brace = i
            open_char = ch
            close_char = "}" if ch == "{" else "]"
            break

    if first_brace < 0:
        return ""

    depth = 0
    in_string = False
    escape_next = False
    for i in range(first_brace, len(text)):
        ch = text[i]
        if escape_next:
            escape_next = False
            continue
        if ch == "\\":
            if in_string:
                escape_next = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == open_char:
            depth += 1
        elif ch == close_char:
            depth -= 1
            if depth == 0:
                return text[first_brace : i + 1]

    return text[first_brace:]
