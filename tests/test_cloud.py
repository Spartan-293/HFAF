from __future__ import annotations

import json
import urllib.error
from typing import Any

import pytest

from hfaf.llm import cloud
from hfaf.llm.cloud import CloudLLM

CLAVE = "sk-clave-super-secreta-no-imprimir"
URL_BASE = "https://servidor-local.invalid/v1/"


class _FakeResponse:
    """Response mínimo compatible con el context manager de urlopen."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self._data = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int = -1) -> bytes:
        return self._data if size < 0 else self._data[:size]


def _respuesta(texto: str = "  respuesta limpia  ") -> dict[str, Any]:
    return {"choices": [{"message": {"content": texto}}]}


def _capturar(monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any]) -> dict[str, Any]:
    captura: dict[str, Any] = {}

    def fake_urlopen(request: Any, timeout: int) -> _FakeResponse:
        captura["request"] = request
        captura["timeout"] = timeout
        return _FakeResponse(payload)

    monkeypatch.setattr(cloud.urllib.request, "urlopen", fake_urlopen)
    return captura


def test_generate_construye_la_peticion_y_extrae_el_contenido(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captura = _capturar(monkeypatch, _respuesta())
    llm = CloudLLM(URL_BASE, "modelo-de-prueba", api_key=CLAVE)

    resultado = llm.generate("hola, mundo")

    assert resultado == "respuesta limpia"
    request = captura["request"]
    assert request.full_url == "https://servidor-local.invalid/v1/chat/completions"
    assert request.get_method() == "POST"
    assert request.get_header("Content-type") == "application/json"
    assert request.get_header("Authorization") == f"Bearer {CLAVE}"
    assert captura["timeout"] == 120
    cuerpo = json.loads(request.data)
    assert cuerpo == {
        "model": "modelo-de-prueba",
        "messages": [{"role": "user", "content": "hola, mundo"}],
        "max_tokens": 512,
        "temperature": 0.2,
    }
    assert "stop" not in cuerpo


def test_generate_respeta_overrides_y_stop(monkeypatch: pytest.MonkeyPatch) -> None:
    captura = _capturar(monkeypatch, _respuesta("listo"))
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE)

    assert llm.generate("dame código", max_tokens=64, temperature=0.9, stop=["FIN"]) == "listo"
    cuerpo = json.loads(captura["request"].data)
    assert cuerpo["max_tokens"] == 64
    assert cuerpo["temperature"] == 0.9
    assert cuerpo["stop"] == ["FIN"]


def test_api_key_por_defecto_desde_el_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", CLAVE)
    captura = _capturar(monkeypatch, _respuesta("ok"))
    llm = CloudLLM(URL_BASE, "modelo")

    assert llm.generate("hola") == "ok"
    assert captura["request"].get_header("Authorization") == f"Bearer {CLAVE}"


def test_sin_api_key_no_envia_authorization(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    captura = _capturar(monkeypatch, _respuesta("ok"))
    llm = CloudLLM(URL_BASE, "modelo")

    assert llm.generate("hola") == "ok"
    assert captura["request"].get_header("Authorization") is None


def test_timeout_se_respeta(monkeypatch: pytest.MonkeyPatch) -> None:
    captura = _capturar(monkeypatch, _respuesta("ok"))
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE, timeout=7)

    llm.generate("hola")
    assert captura["timeout"] == 7


def test_http_error_se_convierte_en_runtime_error_sin_filtrar_la_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: int) -> Any:
        raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr(cloud.urllib.request, "urlopen", fake_urlopen)
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE)

    with pytest.raises(RuntimeError, match="HTTP 401") as info:
        llm.generate("hola")

    assert CLAVE not in str(info.value)


def test_error_de_red_se_convierte_en_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_urlopen(request: Any, timeout: int) -> Any:
        raise urllib.error.URLError("Connection refused")

    monkeypatch.setattr(cloud.urllib.request, "urlopen", fake_urlopen)
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE)

    with pytest.raises(RuntimeError, match="Error de red") as info:
        llm.generate("hola")

    assert CLAVE not in str(info.value)


def test_respuesta_malformada_levanta_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captura = _capturar(monkeypatch, {"choices": []})
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE)

    with pytest.raises(RuntimeError, match="Respuesta inesperada"):
        llm.generate("hola")
    assert captura["request"].get_method() == "POST"


def test_rechaza_http_remoto(monkeypatch: pytest.MonkeyPatch) -> None:
    _capturar(monkeypatch, _respuesta())
    llm = CloudLLM("http://proveedor.invalid/v1", "modelo", api_key=CLAVE)

    with pytest.raises(RuntimeError, match="HTTPS"):
        llm.generate("hola")


def test_bearer_no_viaja_en_redirecciones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captura = _capturar(monkeypatch, _respuesta())
    llm = CloudLLM(URL_BASE, "modelo", api_key=CLAVE)
    llm.generate("hola")
    request = captura["request"]

    # urllib separa estos headers: no se reenvían al seguir un redirect.
    assert request.unredirected_hdrs.get("Authorization") == f"Bearer {CLAVE}"
    assert "Authorization" not in request.headers

