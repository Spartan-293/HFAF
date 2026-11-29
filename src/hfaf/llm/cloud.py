from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

MAX_RESPONSE_BYTES = 2 * 1024 * 1024

from hfaf.llm.base import LLM


class CloudLLM(LLM):
    """Proveedor compatible con la API de chat de OpenAI usando solo la stdlib.

    OpenAI-compatible chat provider built on the standard library only.
    La clave nunca se imprime ni se incluye en los mensajes de error.
    """

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
        timeout: int = 120,
    ) -> None:
        self.base_url = base_url
        self.model = model
        # None explícito cae al entorno; cadena vacía se respeta.
        self._api_key = (
            api_key
            if api_key is not None
            else (
                os.environ.get("OPENAI_API_KEY")
                or os.environ.get("HFAF_CLOUD_API_KEY")
            )
        )
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout

    def _error(self, message: str) -> RuntimeError:
        """Crea un RuntimeError redactando la clave si apareciera en el texto."""
        if self._api_key and self._api_key in message:
            message = message.replace(self._api_key, "***")
        return RuntimeError(message)

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stop: list[str] | None = None,
    ) -> str:
        """Genera una respuesta remota y devuelve el contenido sin espacios."""
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        parsed = urlparse(url)
        if parsed.scheme != "https" and parsed.hostname not in (
            "localhost", "127.0.0.1", "::1"
        ):
            raise self._error(
                "El backend cloud exige HTTPS (solo se permite HTTP en localhost)"
            )
        headers = {"Content-Type": "application/json"}

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
            "temperature": self.temperature if temperature is None else temperature,
        }
        if stop is not None:
            payload["stop"] = stop

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        if self._api_key:
            # add_unredirected_header evita que el Bearer viaje a otro host
            # si el proveedor (o un endpoint hostil) responde con un redirect.
            request.add_unredirected_header(
                "Authorization", f"Bearer {self._api_key}"
            )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = response.read(MAX_RESPONSE_BYTES + 1).decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            raise self._error(
                f"Error HTTP {exc.code} ({exc.reason}) al contactar con {url}"
            ) from None
        except (urllib.error.URLError, OSError) as exc:
            reason = exc.reason if isinstance(exc, urllib.error.URLError) else exc
            raise self._error(f"Error de red al contactar con {url}: {reason}") from None
        if len(body) > MAX_RESPONSE_BYTES:
            raise self._error("Respuesta del proveedor demasiado grande")

        try:
            result = json.loads(body)
            return result["choices"][0]["message"]["content"].strip()
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
            raise self._error("Respuesta inesperada del proveedor de LLM") from exc
