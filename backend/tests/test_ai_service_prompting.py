#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

import asyncio
import json
from types import SimpleNamespace

import anthropic
import httpx
import openai
import pytest

from app.api.v1.config import PUBLIC_ENGINES
from app.core.config import settings
from app.services import ai_service
from app.services.ai_service import AIService, inject_system_prompt


def test_inject_system_prompt_uses_generator_specific_role_when_provided():
    messages = [{"role": "user", "content": "Genera una planificación didáctica"}]

    enriched = inject_system_prompt(
        messages,
        provider="edumind",
        include_knowledge=False,
        generator_type="planning",
    )

    assert len(enriched) == 2
    assert enriched[0]["role"] == "system"
    assert "rol específico" in enriched[0]["content"].lower()
    assert "diseño curricular" in enriched[0]["content"].lower()


def test_inject_system_prompt_preserves_existing_system_message():
    messages = [
        {"role": "system", "content": "Sistema personalizado"},
        {"role": "user", "content": "Consulta"},
    ]

    enriched = inject_system_prompt(
        messages,
        provider="edumind",
        include_knowledge=True,
        generator_type="planning",
    )

    assert enriched == messages


# --- Peticiones a proveedores externos: modelo por defecto y parámetros que admite ---

LIMITE_SALIDA = settings.AI_MAX_OUTPUT_TOKENS + settings.AI_REASONING_MARGIN_TOKENS


def _generar(provider: str, json_mode: bool = False) -> str:
    async def _consumir():
        mensajes = [{"role": "user", "content": "Hola"}]
        return "".join([t async for t in AIService.stream_chat(provider, mensajes, "clave-de-prueba", json_mode=json_mode)])

    return asyncio.run(_consumir())


def _sse(eventos: list[dict], *, con_nombre: bool) -> str:
    lineas = [(f"event: {e['type']}\n" if con_nombre else "") + f"data: {json.dumps(e)}\n\n" for e in eventos]
    return "".join(lineas) + ("" if con_nombre else "data: [DONE]\n\n")


def _transporte(cuerpo: str, peticiones: list[dict]) -> httpx.AsyncClient:
    """Cliente HTTP sin red: el SDK real compone la petición y aquí se guarda su JSON."""

    def _responder(request: httpx.Request) -> httpx.Response:
        peticiones.append(json.loads(request.content))
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=cuerpo)

    return httpx.AsyncClient(transport=httpx.MockTransport(_responder))


@pytest.mark.parametrize("json_mode", [False, True])
def test_chatgpt_usa_modelo_vigente_sin_temperature(monkeypatch, json_mode):
    peticiones: list[dict] = []
    trozo = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m", "choices": [{"index": 0, "delta": {"content": "ok"}}]}
    http = _transporte(_sse([trozo], con_nombre=False), peticiones)
    monkeypatch.setattr(ai_service, "AsyncOpenAI", lambda **kw: openai.AsyncOpenAI(http_client=http, **kw))

    assert _generar("chatgpt", json_mode) == "ok"
    peticion = peticiones[0]
    assert peticion["model"] == settings.OPENAI_DEFAULT_MODEL
    assert peticion["max_completion_tokens"] == LIMITE_SALIDA
    assert not {"temperature", "max_tokens"} & peticion.keys()
    assert ("response_format" in peticion) is json_mode


def test_claude_usa_modelo_vigente_sin_temperature_y_omite_el_razonamiento(monkeypatch):
    peticiones: list[dict] = []
    eventos = [
        {"type": "message_start", "message": {"id": "m", "type": "message", "role": "assistant", "model": "m", "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": "", "signature": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "thinking_delta", "thinking": "razonamiento interno"}},
        {"type": "content_block_stop", "index": 0},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "ok"}},
        {"type": "content_block_stop", "index": 1},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 2}},
        {"type": "message_stop"},
    ]
    http = _transporte(_sse(eventos, con_nombre=True), peticiones)
    original = anthropic.AsyncAnthropic
    monkeypatch.setattr(anthropic, "AsyncAnthropic", lambda **kw: original(http_client=http, **kw))

    assert _generar("claude") == "ok"
    peticion = peticiones[0]
    assert peticion["model"] == settings.CLAUDE_DEFAULT_MODEL
    assert peticion["max_tokens"] == LIMITE_SALIDA
    assert not {"temperature", "top_p", "top_k"} & peticion.keys()


def test_gemini_usa_modelo_vigente_sin_temperature(monkeypatch):
    llamadas: list[dict] = []

    async def _dns_ok(*args, **kwargs):
        return True, None

    async def _generate(**kwargs):
        llamadas.append(kwargs)

        async def _trozos():
            yield SimpleNamespace(text="ok")

        return _trozos()

    cliente = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content_stream=_generate)))
    monkeypatch.setattr(ai_service, "_resolve_host_fast", _dns_ok)
    monkeypatch.setattr(ai_service.genai, "Client", lambda **kw: cliente)

    assert _generar("gemini", json_mode=True) == "ok"
    config = llamadas[0]["config"]
    assert llamadas[0]["model"] == settings.GEMINI_DEFAULT_MODEL
    assert config.temperature is None and config.top_p is None
    assert config.max_output_tokens == LIMITE_SALIDA
    assert config.response_mime_type == "application/json"


def test_catalogo_anuncia_el_modelo_que_se_usa():
    descripciones = {motor["id"]: motor["desc"] for motor in PUBLIC_ENGINES}
    assert settings.OPENAI_DEFAULT_MODEL in descripciones["chatgpt"]
    assert settings.CLAUDE_DEFAULT_MODEL in descripciones["claude"]
    assert settings.GEMINI_DEFAULT_MODEL in descripciones["gemini"]
