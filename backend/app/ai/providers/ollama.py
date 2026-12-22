"""Ollama local HTTP inference provider adapter (never auto-pulls models)."""

from collections.abc import AsyncIterator
import json
import time

import httpx

from app.ai.base import InferenceProvider
from app.ai.exceptions import (
    InferenceError,
    ModelNotFoundError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.ai.types import (
    ChatMessage,
    InferenceOptions,
    InferenceResponse,
    ModelInfo,
    ProviderStatus,
    StreamChunk,
)


def _normalize_model_tag(name: str) -> str:
    trimmed = name.strip()
    if ":" not in trimmed and trimmed:
        return f"{trimmed}:latest"
    return trimmed


def _model_matches(configured: str, installed_names: list[str]) -> bool:
    if not configured.strip():
        return False
    target = configured.strip()
    target_norm = _normalize_model_tag(target)
    return any(
        inst == target or _normalize_model_tag(inst) == target_norm
        for inst in installed_names
    )


def _parse_model_item(raw: dict[str, object]) -> ModelInfo:
    details = raw.get("details")
    details_map = details if isinstance(details, dict) else {}
    size_raw = raw.get("size")
    size_bytes = int(size_raw) if isinstance(size_raw, (int, float)) else None
    return ModelInfo(
        name=str(raw.get("name", "")),
        provider="ollama",
        size_bytes=size_bytes,
        parameter_size=(
            str(details_map["parameter_size"]) if details_map.get("parameter_size") else None
        ),
        quantization=(
            str(details_map["quantization_level"])
            if details_map.get("quantization_level")
            else None
        ),
        family=str(details_map["family"]) if details_map.get("family") else None,
        modified_at=str(raw["modified_at"]) if raw.get("modified_at") else None,
    )


class OllamaProvider(InferenceProvider):
    """Connects to a self-hosted Ollama HTTP server using CPU-safe options."""

    provider_name = "ollama"

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        probe_timeout_seconds: float = 4.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.probe_timeout_seconds = probe_timeout_seconds
        self._http_client = http_client

    def _build_client(self, timeout: httpx.Timeout) -> tuple[httpx.AsyncClient, bool]:
        if self._http_client is not None:
            return self._http_client, False
        return httpx.AsyncClient(base_url=self.base_url, timeout=timeout), True

    def _build_chat_payload(
        self,
        messages: list[ChatMessage],
        options: InferenceOptions,
        *,
        stream: bool,
    ) -> dict[str, object]:
        return {
            "model": options.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": stream,
            "keep_alive": options.keep_alive,
            "options": {
                "temperature": options.temperature,
                "num_predict": options.max_tokens,
                "num_ctx": options.context_length,
                "num_thread": options.threads,
                "num_gpu": options.gpu_layers,
            },
        }

    async def list_models(self) -> list[ModelInfo]:
        timeout = httpx.Timeout(connect=self.probe_timeout_seconds, read=self.probe_timeout_seconds, write=5.0, pool=5.0)
        client, owns_client = self._build_client(timeout)
        try:
            response = await client.get(f"{self.base_url}/api/tags", timeout=timeout)
            if response.status_code != 200:
                raise InferenceError(
                    f"Ollama returned HTTP {response.status_code} while listing models."
                )
            data = response.json()
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Timed out connecting to Ollama at {self.base_url}."
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(
                f"Ollama is not reachable at {self.base_url}. Install and start Ollama to enable local AI."
            ) from exc
        except ValueError as exc:
            raise InferenceError("Ollama returned invalid JSON from /api/tags.") from exc
        finally:
            if owns_client:
                await client.aclose()

        raw_models = data.get("models", []) if isinstance(data, dict) else []
        return [
            _parse_model_item(item)
            for item in raw_models
            if isinstance(item, dict) and item.get("name")
        ]

    async def health_check(self, configured_model: str) -> ProviderStatus:
        start = time.perf_counter()
        try:
            models = await self.list_models()
        except ProviderTimeoutError as exc:
            return ProviderStatus(
                provider=self.provider_name,
                available=False,
                base_url=self.base_url,
                configured_model=configured_model,
                model_available=False,
                error_code=exc.code,
                error_message=exc.message,
            )
        except (ProviderUnavailableError, InferenceError) as exc:
            return ProviderStatus(
                provider=self.provider_name,
                available=False,
                base_url=self.base_url,
                configured_model=configured_model,
                model_available=False,
                error_code=exc.code,
                error_message=exc.message,
            )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 1)
        names = [m.name for m in models]
        model_available = _model_matches(configured_model, names)
        error_code = None if model_available else "model_not_found"
        error_message = (
            None
            if model_available
            else (
                f"Model '{configured_model}' is not installed in Ollama. "
                f"Download it manually when ready with: ollama pull {configured_model}"
            )
        )
        return ProviderStatus(
            provider=self.provider_name,
            available=True,
            base_url=self.base_url,
            configured_model=configured_model,
            model_available=model_available,
            latency_ms=latency_ms,
            error_code=error_code,
            error_message=error_message,
            models=models,
        )

    async def generate(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> InferenceResponse:
        timeout = httpx.Timeout(
            connect=self.probe_timeout_seconds,
            read=options.timeout_seconds,
            write=10.0,
            pool=5.0,
        )
        payload = self._build_chat_payload(messages, options, stream=False)
        start = time.perf_counter()
        client, owns_client = self._build_client(timeout)
        try:
            response = await client.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                f"Ollama generation timed out after {int(options.timeout_seconds)}s. "
                "Try a smaller model or lower context/output limits."
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderUnavailableError(
                f"Ollama is not reachable at {self.base_url}. Ensure Ollama is running."
            ) from exc
        finally:
            if owns_client:
                await client.aclose()

        if response.status_code == 404:
            raise ModelNotFoundError(
                f"Model '{options.model}' is not installed in Ollama. "
                f"Pull it manually with: ollama pull {options.model}"
            )
        if response.status_code != 200:
            detail = self._extract_error_detail(response)
            if "not found" in detail.lower() and "model" in detail.lower():
                raise ModelNotFoundError(
                    f"Model '{options.model}' is not installed in Ollama. "
                    f"Pull it manually with: ollama pull {options.model}"
                )
            raise InferenceError(f"Ollama returned HTTP {response.status_code}: {detail}")

        try:
            data = response.json()
        except ValueError as exc:
            raise InferenceError("Ollama returned invalid JSON from /api/chat.") from exc

        message_obj = data.get("message") if isinstance(data, dict) else None
        content = (
            str(message_obj.get("content", "")) if isinstance(message_obj, dict) else ""
        )
        duration_ms = round((time.perf_counter() - start) * 1000.0, 1)
        prompt_eval = data.get("prompt_eval_count") if isinstance(data, dict) else None
        eval_count = data.get("eval_count") if isinstance(data, dict) else None
        return InferenceResponse(
            content=content,
            model=str(data.get("model", options.model)) if isinstance(data, dict) else options.model,
            provider=self.provider_name,
            done_reason=str(data["done_reason"]) if isinstance(data, dict) and data.get("done_reason") else None,
            prompt_tokens=int(prompt_eval) if isinstance(prompt_eval, (int, float)) else None,
            completion_tokens=int(eval_count) if isinstance(eval_count, (int, float)) else None,
            duration_ms=duration_ms,
            verified=False,
        )

    async def stream(
        self, messages: list[ChatMessage], options: InferenceOptions
    ) -> AsyncIterator[StreamChunk]:
        timeout = httpx.Timeout(
            connect=self.probe_timeout_seconds,
            read=options.timeout_seconds,
            write=10.0,
            pool=5.0,
        )
        payload = self._build_chat_payload(messages, options, stream=True)
        client, owns_client = self._build_client(timeout)
        try:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=timeout,
            ) as response:
                if response.status_code == 404:
                    yield StreamChunk(
                        done=True,
                        model=options.model,
                        provider=self.provider_name,
                        error_code="model_not_found",
                        error_message=(
                            f"Model '{options.model}' is not installed in Ollama. "
                            f"Pull it manually with: ollama pull {options.model}"
                        ),
                    )
                    return
                if response.status_code != 200:
                    await response.aread()
                    detail = self._extract_error_detail(response)
                    code = (
                        "model_not_found"
                        if "not found" in detail.lower() and "model" in detail.lower()
                        else "inference_error"
                    )
                    yield StreamChunk(
                        done=True,
                        model=options.model,
                        provider=self.provider_name,
                        error_code=code,
                        error_message=detail or f"Ollama returned HTTP {response.status_code}.",
                    )
                    return

                async for line in response.aiter_lines():
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        data = json.loads(stripped)
                    except ValueError:
                        yield StreamChunk(
                            done=True,
                            model=options.model,
                            provider=self.provider_name,
                            error_code="inference_error",
                            error_message="Ollama returned malformed stream JSON.",
                        )
                        return

                    if isinstance(data, dict) and data.get("error"):
                        err_text = str(data["error"])
                        yield StreamChunk(
                            done=True,
                            model=options.model,
                            provider=self.provider_name,
                            error_code=(
                                "model_not_found"
                                if "not found" in err_text.lower()
                                else "inference_error"
                            ),
                            error_message=err_text,
                        )
                        return

                    message_obj = data.get("message") if isinstance(data, dict) else None
                    delta = (
                        str(message_obj.get("content", ""))
                        if isinstance(message_obj, dict)
                        else ""
                    )
                    done = bool(data.get("done", False)) if isinstance(data, dict) else False
                    prompt_eval = data.get("prompt_eval_count") if isinstance(data, dict) else None
                    eval_count = data.get("eval_count") if isinstance(data, dict) else None
                    yield StreamChunk(
                        delta=delta,
                        done=done,
                        model=str(data.get("model", options.model)) if isinstance(data, dict) else options.model,
                        provider=self.provider_name,
                        done_reason=(
                            str(data["done_reason"])
                            if isinstance(data, dict) and data.get("done_reason")
                            else None
                        ),
                        prompt_tokens=int(prompt_eval) if isinstance(prompt_eval, (int, float)) else None,
                        completion_tokens=int(eval_count) if isinstance(eval_count, (int, float)) else None,
                    )
                    if done:
                        return
        except httpx.TimeoutException:
            yield StreamChunk(
                done=True,
                model=options.model,
                provider=self.provider_name,
                error_code="provider_timeout",
                error_message=(
                    f"Ollama stream timed out after {int(options.timeout_seconds)}s. "
                    "Try a smaller model or lower context/output limits."
                ),
            )
        except httpx.RequestError:
            yield StreamChunk(
                done=True,
                model=options.model,
                provider=self.provider_name,
                error_code="provider_unavailable",
                error_message=(
                    f"Ollama is not reachable at {self.base_url}. Ensure Ollama is running."
                ),
            )
        finally:
            if owns_client:
                await client.aclose()

    @staticmethod
    def _extract_error_detail(response: httpx.Response) -> str:
        try:
            body = response.json()
            if isinstance(body, dict) and body.get("error"):
                return str(body["error"])
        except ValueError:
            pass
        return response.text.strip()[:300] or f"HTTP {response.status_code}"
