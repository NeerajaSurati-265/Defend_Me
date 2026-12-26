"""One real provider for any service with an OpenAI-compatible chat API."""

from urllib.parse import urlsplit

import httpx

from .base import (
    BadReply, LLMError, LLMReply, LLMRequest, Prompt, ProviderBusy, ProviderDown, SchemaUnsupported,
)  # fmt: skip


class OpenAICompatibleProvider:
    name = "openai_compatible"

    def __init__(
        self, base_url: str, api_key: str, model: str, reasoning_effort: str = "", client: httpx.Client | None = None
    ):
        self._url = base_url.rstrip("/") + "/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._model = model
        self._reasoning_effort = reasoning_effort
        self._client = client or httpx.Client(timeout=httpx.Timeout(90, connect=10))
        # Groq prefers the newer name. The older one is accepted by the other services.
        is_groq = (urlsplit(base_url).hostname or "").endswith("groq.com")
        self._max_tokens_name = "max_completion_tokens" if is_groq else "max_tokens"
        self.schema_in_prompt = False

    def complete(self, request: LLMRequest, prompt: Prompt) -> LLMReply:
        body: dict = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": prompt.system},
                {"role": "user", "content": prompt.user},
            ],
            self._max_tokens_name: prompt.max_output_tokens,
            "temperature": 0.4,
        }
        if self.schema_in_prompt:
            body["response_format"] = {"type": "json_object"}
        else:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": request.purpose, "strict": True, "schema": prompt.schema},
            }
        if self._reasoning_effort:
            body["reasoning_effort"] = self._reasoning_effort

        try:
            response = self._client.post(self._url, json=body, headers=self._headers)
        except httpx.HTTPError:
            raise ProviderDown
        if response.status_code != 200:
            self._raise_for(response)

        try:
            payload = response.json()
            choice = payload["choices"][0]
            text = choice["message"].get("content") or ""
            usage = payload.get("usage") or {}
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise BadReply("the service sent an unexpected response")
        if choice.get("finish_reason") == "length" and not text.rstrip().endswith("}"):
            text = ""  # cut off; the client will ask for a valid reply once more
        return LLMReply(text, usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0)

    def _raise_for(self, response: httpx.Response) -> None:
        status = response.status_code
        if status == 429:
            raise ProviderBusy(_seconds(response.headers.get("retry-after")))
        if status >= 500:
            raise ProviderDown
        if status in (401, 403):
            raise LLMError("The AI service refused the key. Check LLM_API_KEY in .env.")
        if status == 404:
            raise LLMError("The AI service does not know this model or address. Check LLM_MODEL and LLM_BASE_URL in .env.")
        if status == 413:
            raise LLMError("The AI service says this request is too large.")
        if status == 400:
            if "json_validate_failed" in response.text or "does not match the expected schema" in response.text:
                raise BadReply("the reply did not match the schema")
            if not self.schema_in_prompt:
                self.schema_in_prompt = True
                raise SchemaUnsupported
        raise LLMError(f"The AI service refused the request (status {status}). Check the settings in .env.")


def _seconds(value: str | None) -> float:
    try:
        return max(float(value or ""), 0)
    except ValueError:
        return 30
