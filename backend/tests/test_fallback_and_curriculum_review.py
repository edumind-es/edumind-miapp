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
from uuid import uuid4

import pytest
from sqlmodel import Session

from app.api.v1 import auth as auth_module
from app.api.v1 import generators as generators_module
from app.core import config
from app.db import engine
from app.models import User, UserRole
from app.services.curriculum_matrix_service import CurriculumMatrixService

MATRIZ = "galicia/primaria/educacion-fisica/5o"


@pytest.fixture(autouse=True)
def _limitador_limpio():
    """El límite por minuto de cada generador es por IP y todas las pruebas comparten la del cliente de pruebas."""
    from app.core.rate_limit import limiter

    limiter.reset()


def _usuario() -> dict:
    tag = uuid4().hex[:8]
    with Session(engine) as session:
        user = User(username=f"fb_{tag}", email=f"fb_{tag}@example.com", role=UserRole.DOCENTE, hashed_password="x")
        session.add(user)
        session.commit()
        username = user.username
    return {"Authorization": f"Bearer {auth_module.create_access_token({'sub': username})}"}


def _falso_stream(respuestas: dict[str, list[str]], llamadas: list[str]):
    async def _stream_chat(provider, messages, api_key, model=None, generator_type=None, json_mode=False):
        llamadas.append(provider)
        for chunk in respuestas.get(provider, ["Error: motor sin respuesta"]):
            yield chunk

    return _stream_chat


def test_validate_cited_codes_distingue_codigos_reales_de_inventados():
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    resultado = CurriculumMatrixService.validate_cited_codes(
        MATRIZ, "Se trabaja el criterio CE1.1 y el saber B1.2; también se cita ce9.9 y B7.4."
    )
    assert "CE1.1" in resultado["citados"] and "B1.2" in resultado["citados"]
    assert resultado["desconocidos"] == ["CE9.9", "B7.4"]


def test_core_caido_cae_a_gemma_para_usuarios_registrados(client, api_v1_prefix, monkeypatch):
    llamadas: list[str] = []
    monkeypatch.setattr(config.settings, "MANAGED_FALLBACK_TO_OLLAMA", "registered")
    monkeypatch.setattr(config.settings, "AI_TRANSIENT_RETRIES", 0)
    monkeypatch.setattr(
        generators_module.AIService,
        "stream_chat",
        staticmethod(_falso_stream({"edumind": ["Error: Servicio EDUmind no disponible temporalmente."], "ollama": ["Sesión ", "generada."]}, llamadas)),
    )
    resp = client.post(
        f"{api_v1_prefix}/generators/session",
        json={"tema": "Saltos", "curso": "5º Primaria", "descripcion": "Sesión de saltos con combas", "provider": "edumind"},
        headers=_usuario(),
    )
    assert resp.status_code == 200, resp.text
    assert "Gemma 4" in resp.text
    assert "Sesión generada." in resp.text
    assert llamadas == ["edumind", "ollama"]


def test_core_caido_sin_sesion_no_usa_gemma(client, api_v1_prefix, monkeypatch):
    llamadas: list[str] = []
    monkeypatch.setattr(config.settings, "MANAGED_FALLBACK_TO_OLLAMA", "registered")
    monkeypatch.setattr(config.settings, "AI_TRANSIENT_RETRIES", 0)
    monkeypatch.setattr(
        generators_module.AIService,
        "stream_chat",
        staticmethod(_falso_stream({"edumind": ["Error: Servicio EDUmind no disponible temporalmente."], "ollama": ["no debería verse"]}, llamadas)),
    )
    resp = client.post(
        f"{api_v1_prefix}/generators/session",
        json={"tema": "Saltos", "curso": "5º Primaria", "descripcion": "Sesión de saltos con combas", "provider": "edumind"},
    )
    assert resp.status_code == 200
    assert resp.text.lstrip().startswith("Error:")
    assert llamadas == ["edumind"]


def test_salida_con_codigos_inventados_recibe_aviso_de_revision(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    monkeypatch.setattr(
        generators_module.AIService,
        "stream_chat",
        staticmethod(_falso_stream({"edumind": ["Trabajamos CE1.1 y también CE8.7 en la sesión."]}, [])),
    )
    resp = client.post(
        f"{api_v1_prefix}/generators/session",
        json={
            "tema": "Saltos", "curso": "5º Primaria", "descripcion": "Sesión de saltos con combas",
            "provider": "edumind", "matriz_curricular": {"id": MATRIZ, "criterios": ["CE1.1"]},
        },
        headers=_usuario(),
    )
    assert resp.status_code == 200, resp.text
    assert "[Revisión curricular]" in resp.text
    assert "CE8.7" in resp.text


def _recoger(provider: str, guiones: list[list], monkeypatch) -> tuple[list[str], Exception | None, int]:
    """Consume _provider_stream con una respuesta guionizada por intento (un trozo Exception se lanza)."""
    llamadas = 0

    async def _stream_chat(*args, **kwargs):
        nonlocal llamadas
        guion = guiones[min(llamadas, len(guiones) - 1)]
        llamadas += 1
        for trozo in guion:
            if isinstance(trozo, Exception):
                raise trozo
            yield trozo

    async def _sin_espera(_segundos):
        return None

    monkeypatch.setattr(config.settings, "AI_TRANSIENT_RETRIES", 1)
    monkeypatch.setattr(config.settings, "MANAGED_FALLBACK_TO_OLLAMA", "off")
    monkeypatch.setattr(generators_module.AIService, "stream_chat", staticmethod(_stream_chat))
    monkeypatch.setattr(generators_module.asyncio, "sleep", _sin_espera)

    async def _consumir():
        trozos: list[str] = []
        try:
            async for trozo in generators_module._provider_stream(provider, [], None, "session", None, {}):
                trozos.append(trozo)
        except Exception as exc:
            return trozos, exc
        return trozos, None

    trozos, error = asyncio.run(_consumir())
    return trozos, error, llamadas


def test_error_inicial_se_reintenta_y_no_se_muestra(monkeypatch):
    assert _recoger("edumind", [["Error: Core caído"], ["Texto ", "bueno"]], monkeypatch) == (["Texto ", "bueno"], None, 2)


def test_error_inicial_repetido_se_muestra_una_vez(monkeypatch):
    assert _recoger("edumind", [["Error: Core caído"]], monkeypatch) == (["Error: Core caído"], None, 2)


def test_corte_tras_emitir_texto_no_se_reintenta(monkeypatch):
    corte = RuntimeError("corte")
    assert _recoger("edumind", [["PARTE 1 ", corte], ["repetido"]], monkeypatch) == (["PARTE 1 "], corte, 1)


def test_error_en_mitad_del_texto_no_se_reintenta(monkeypatch):
    trozos, error, llamadas = _recoger("edumind", [["PARTE 1 ", "Error: caído"], ["repetido"]], monkeypatch)
    assert (trozos, error, llamadas) == (["PARTE 1 ", "Error: caído"], None, 1)


def test_proveedor_con_clave_del_usuario_no_se_reintenta(monkeypatch):
    assert _recoger("chatgpt", [["Error: cuota"]], monkeypatch)[2] == 1


# --- Sin currículo elegido los códigos no se pueden contrastar -----------------------------

RUBRICA_FORM = {"nombre": "Debate", "area": "Lengua", "descripcion": "Debate en clase sobre el reciclaje", "criterios": 1}


def _rubrica_json(codigo: str | None) -> str:
    import json

    criterio: dict = {"criterio": "Argumenta con claridad", "descriptores": ["a", "b", "c", "d"]}
    if codigo:
        criterio["codigo_curricular"] = codigo
    return json.dumps(
        {
            "titulo": "Debate",
            "niveles": ["Insuficiente", "Suficiente", "Notable", "Sobresaliente"],
            "criterios": [criterio],
            "requiere_revision_humana": False,
        },
        ensure_ascii=False,
    )


def _sin_cola(monkeypatch) -> None:
    """Cada prueba crea un usuario: sin esto los huecos de la cola se agotan y afectan a otras pruebas."""
    from app.core.queue_manager import QueueStatus

    async def _reserve_slot(*_args, **_kwargs):
        return QueueStatus(is_active=True, position=0, estimated_wait_seconds=0, message="Connected", backend="memory")

    monkeypatch.setattr("app.api.v1.generators.queue_manager.reserve_slot", _reserve_slot)


def _generar_rubrica(client, api_v1_prefix, monkeypatch, salida: str, extra: dict | None = None) -> dict:
    _sin_cola(monkeypatch)
    monkeypatch.setattr(generators_module.AIService, "stream_chat", staticmethod(_falso_stream({"edumind": [salida]}, [])))
    resp = client.post(
        f"{api_v1_prefix}/generators/rubrics",
        json={**RUBRICA_FORM, "provider": "edumind", **(extra or {})},
        headers=_usuario(),
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_find_uncontrasted_codes_reconoce_las_formas_de_codigo():
    texto = "Criterios CE1.1, CC.LL.L.3.2 y OBJ4; saberes B2.3 y B.1.1. La versión v1.2 del 3.5 % en el nivel B2 no cuenta."
    assert CurriculumMatrixService.find_uncontrasted_codes(texto) == ["CE1.1", "CC.LL.L.3.2", "OBJ4", "B2.3", "B.1.1"]
    assert CurriculumMatrixService.find_uncontrasted_codes("Texto sin códigos, con 2.5 puntos.") == []


def test_sin_curriculo_los_codigos_de_la_rubrica_exigen_revision_humana(client, api_v1_prefix, monkeypatch):
    doc = _generar_rubrica(client, api_v1_prefix, monkeypatch, _rubrica_json("CC.LL.L.3.2"))
    assert doc["requiere_revision_humana"] is True
    revision = doc["_revision_curricular"]
    assert revision["contrastado"] is False
    assert revision["codigos_no_contrastados"] == ["CC.LL.L.3.2"]
    assert "No se ha elegido currículo" in revision["motivo"]


def test_sin_curriculo_un_codigo_sin_forma_reconocible_tambien_se_marca(client, api_v1_prefix, monkeypatch):
    doc = _generar_rubrica(client, api_v1_prefix, monkeypatch, _rubrica_json("Criterio 3 del área"))
    assert doc["requiere_revision_humana"] is True
    assert doc["_revision_curricular"]["codigos_no_contrastados"] == ["Criterio 3 del área"]


def test_sin_curriculo_y_sin_codigos_la_salida_no_se_toca(client, api_v1_prefix, monkeypatch):
    doc = _generar_rubrica(client, api_v1_prefix, monkeypatch, _rubrica_json(None))
    assert doc["requiere_revision_humana"] is False
    assert "_revision_curricular" not in doc


def test_matriz_que_no_existe_cuenta_como_sin_curriculo(client, api_v1_prefix, monkeypatch):
    doc = _generar_rubrica(
        client, api_v1_prefix, monkeypatch, _rubrica_json("CE1.1"), {"matriz_curricular": {"id": "no/existe/esta/matriz"}}
    )
    assert doc["requiere_revision_humana"] is True
    assert doc["_revision_curricular"]["codigos_no_contrastados"] == ["CE1.1"]


def test_con_curriculo_y_codigos_validos_sigue_sin_aviso(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    doc = _generar_rubrica(
        client, api_v1_prefix, monkeypatch, _rubrica_json("CE1.1"), {"matriz_curricular": {"id": MATRIZ, "criterios": ["CE1.1"]}}
    )
    assert doc["requiere_revision_humana"] is False
    assert "_revision_curricular" not in doc


def test_con_curriculo_y_codigo_inventado_se_detecta_como_antes(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    doc = _generar_rubrica(
        client, api_v1_prefix, monkeypatch, _rubrica_json("CE8.7"), {"matriz_curricular": {"id": MATRIZ, "criterios": ["CE1.1"]}}
    )
    revision = doc["_revision_curricular"]
    assert revision["matriz"] == MATRIZ
    assert revision["codigos_no_encontrados"] == ["CE8.7"]
    assert "codigos_no_contrastados" not in revision
    assert doc["requiere_revision_humana"] is True
    assert "no están en el currículo elegido" in revision["motivo"]


def test_sin_curriculo_el_texto_plano_lleva_la_linea_de_aviso(client, api_v1_prefix, monkeypatch):
    _sin_cola(monkeypatch)
    monkeypatch.setattr(
        generators_module.AIService,
        "stream_chat",
        staticmethod(_falso_stream({"edumind": ["Trabajamos CE1.1 y también CE8.7 en la sesión."]}, [])),
    )
    resp = client.post(
        f"{api_v1_prefix}/generators/session",
        json={"tema": "Saltos", "curso": "5º Primaria", "descripcion": "Sesión de saltos con combas", "provider": "edumind"},
        headers=_usuario(),
    )
    assert resp.status_code == 200, resp.text
    assert "[Revisión curricular]: No se ha elegido currículo: los códigos no están contrastados." in resp.text
    assert "Códigos sin contrastar: CE1.1, CE8.7. Revísalos" in resp.text


def test_el_prompt_sin_curriculo_pide_no_citar_codigos():
    from app.core.prompt_registry import get_generator_prompt

    sin = get_generator_prompt("rubrics", dict(RUBRICA_FORM)).prompt_text
    assert "SIN MARCO CURRICULAR OFICIAL" in sin and "No cites ni inventes códigos" in sin
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    con = get_generator_prompt(
        "rubrics",
        CurriculumMatrixService.enrich_generator_payload({**RUBRICA_FORM, "matriz_curricular": {"id": MATRIZ, "criterios": ["CE1.1"]}}),
    ).prompt_text
    assert "SIN MARCO CURRICULAR OFICIAL" not in con and "MARCO CURRICULAR OFICIAL" in con


# --- Uso sin cuenta: el marco curricular no debe disparar el límite de tamaño ---------------

MATRIZ_LENGUA = "galicia/primaria/lengua-castellana-y-literatura/6o"


def _anonimo_sin_cuota(monkeypatch) -> None:
    """Deja fuera el cupo por ventana (lo comparten todas las pruebas); el límite de tamaño sigue activo."""
    from app.services.admission_control_service import admission_control

    _sin_cola(monkeypatch)
    monkeypatch.setattr(admission_control, "_check_anonymous_limits", lambda **_kwargs: (True, None, 0))


def test_sin_cuenta_rubrica_con_criterios_y_sin_saberes_no_da_413(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ_LENGUA):
        pytest.skip("matriz no disponible en el índice")
    _anonimo_sin_cuota(monkeypatch)
    recibido: dict = {}

    async def _stream_chat(provider, messages, api_key, model=None, generator_type=None, json_mode=False):
        recibido["prompt"] = messages[-1]["content"]
        yield _rubrica_json("CE1.1")

    monkeypatch.setattr(generators_module.AIService, "stream_chat", staticmethod(_stream_chat))
    resp = client.post(
        f"{api_v1_prefix}/generators/rubrics",
        json={**RUBRICA_FORM, "provider": "edumind", "matriz_curricular": {"id": MATRIZ_LENGUA, "criterios": ["CE1.1", "CE1.2"], "saberes": []}},
    )
    assert resp.status_code == 200, resp.text
    assert len(recibido["prompt"]) < config.settings.ADMISSION_ANON_MAX_INPUT_CHARS
    assert "CE1.1" in recibido["prompt"] and "Saberes básicos:" not in recibido["prompt"]


def test_sin_cuenta_el_limite_sigue_y_el_mensaje_lo_explica(client, api_v1_prefix, monkeypatch):
    _anonimo_sin_cuota(monkeypatch)
    llamadas: list[str] = []
    monkeypatch.setattr(generators_module.AIService, "stream_chat", staticmethod(_falso_stream({"edumind": [_rubrica_json(None)]}, llamadas)))
    resp = client.post(
        f"{api_v1_prefix}/generators/rubrics",
        json={**RUBRICA_FORM, "descripcion": "Debate. " * 1500, "provider": "edumind"},
    )
    assert resp.status_code == 413
    detalle = resp.json()["detail"]
    assert "demasiado largo para usarla sin cuenta" in detalle
    assert f"el límite es {config.settings.ADMISSION_ANON_MAX_INPUT_CHARS}" in detalle
    assert "inicia sesión" in detalle
    assert llamadas == []  # no se llega a llamar al motor


# --- Con currículo elegido, cualquier código ajeno a la matriz se señala -------------------

CON_MATRIZ = {"matriz_curricular": {"id": MATRIZ, "criterios": ["CE1.1"]}}


def _ajenos(texto: str, matriz: str = MATRIZ) -> list[str]:
    if not CurriculumMatrixService.get_matriz(matriz):
        pytest.skip("matriz no disponible en el índice")
    return CurriculumMatrixService.validate_cited_codes(matriz, texto)["desconocidos"]


@pytest.mark.parametrize("codigo", ["CC.LL.L.3.2", "EFI.3.A.1.1", "EF.9.9", "CE 9.9", "CE-9.9", "OBJ99", "CCL9", "Z.7.7", "9.9", "Criterio 3 del área"])
def test_con_curriculo_un_codigo_de_otra_forma_exige_revision(client, api_v1_prefix, monkeypatch, codigo):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    doc = _generar_rubrica(client, api_v1_prefix, monkeypatch, _rubrica_json(codigo), CON_MATRIZ)
    assert doc["requiere_revision_humana"] is True
    assert doc["_revision_curricular"]["codigos_no_encontrados"] == [codigo]
    assert "codigos_del_formulario" not in doc["_revision_curricular"]


@pytest.mark.parametrize(
    "texto",
    [
        "Nivel B2.1 del MCER, niveles A2 y B2.2, y C1.1 (MCER).",
        "Descriptores CCL1, STEM2, CPSAA3, CPSAA3.1 y CE3.",
        "Según el RD 157/2022, el D.155/2022, el art. 5.1 y la Ley 4/2011 (BOE-A-2022-3296).",
        "1.1 Introducción\n2.3.1 Desarrollo\nEl 15.01.2027 a las 10.30, nota media 7.5 y 2.5 puntos.",
        "Criterio 2.5 puntos. Folio A4, vitamina B12, HTML5.1, COVID-19, CO2, MP3 y versión v1.2.",
        "Criterios CE1.1, CE 1.1, CE.1.1 y criterio 1.1; competencia CE1, bloque B1 y saber B1.2.",
        "Ver https://ejemplo.es/CE9.9/B9.9",
    ],
)
def test_lo_que_no_es_un_codigo_ajeno_no_se_marca(texto):
    assert _ajenos(texto) == []


def test_codigos_numericos_sueltos_se_miran_por_contexto():
    assert _ajenos("Se evalúa con el criterio 9.9 y los criterios 1.1, 8.8 y 7.7.") == ["9.9", "8.8", "7.7"]
    assert _ajenos("Criterios de evaluación:\n- 1.1: Uno\n- 9.8: Otro\n\nDesarrollo\n- 9.7 metros") == ["9.8"]


def test_codigo_tras_un_salto_de_linea_en_json_no_se_escapa():
    assert _ajenos('{"observaciones": "Lista:\\nCE9.9"}') == ["CE9.9"]


def test_ningun_codigo_propio_de_una_matriz_se_da_por_ajeno():
    """Muestra del índice (1 de cada 15); el recorrido completo se hizo al escribir el cambio."""
    for resumen in CurriculumMatrixService._matrices()[::15]:
        matriz = CurriculumMatrixService.get_matriz(resumen["id"])
        codigos = [
            item["codigo"]
            for clave in ("competencias_especificas", "criterios", "saberes", "bloques")
            for item in matriz.get(clave) or []
            if item.get("codigo")
        ]
        assert _ajenos("\n".join(f"- {c}: texto" for c in codigos), matriz["id"]) == []
        assert _ajenos(CurriculumMatrixService.build_prompt_context(matriz["id"]), matriz["id"]) == []


def test_codigo_escrito_por_el_docente_se_senala_sin_llamarlo_inventado(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    extra = {**CON_MATRIZ, "descripcion": "Debate en clase. Quiero trabajar cc.ll.l.3.2"}
    doc = _generar_rubrica(client, api_v1_prefix, monkeypatch, _rubrica_json("CC.LL.L.3.2"), extra)
    assert doc["requiere_revision_humana"] is True
    assert doc["_revision_curricular"]["codigos_del_formulario"] == ["CC.LL.L.3.2"]
    assert "inventad" not in str(doc["_revision_curricular"])

    doc = _generar_rubrica(
        client, api_v1_prefix, monkeypatch, _rubrica_json("CE9.9"), {"descripcion": "Debate con el criterio 9.9 del área"}
    )
    assert doc["_revision_curricular"]["codigos_del_formulario"] == ["CE9.9"]
    assert "inventad" not in str(doc["_revision_curricular"])


def test_con_curriculo_el_texto_plano_lleva_el_motivo(client, api_v1_prefix, monkeypatch):
    if not CurriculumMatrixService.get_matriz(MATRIZ):
        pytest.skip("matriz no disponible en el índice")
    _sin_cola(monkeypatch)
    salida = "Trabajamos CE1.1, CC.LL.L.3.2 y B9.9."
    monkeypatch.setattr(generators_module.AIService, "stream_chat", staticmethod(_falso_stream({"edumind": [salida]}, [])))
    resp = client.post(
        f"{api_v1_prefix}/generators/session",
        json={"tema": "Saltos", "curso": "5º Primaria", "descripcion": "Sesión de saltos, saber B9.9", "provider": "edumind", **CON_MATRIZ},
        headers=_usuario(),
    )
    assert resp.status_code == 200, resp.text
    assert (
        "[Revisión curricular]: revisión humana necesaria. Códigos que no están en el currículo elegido, "
        f"matriz {MATRIZ}: CC.LL.L.3.2, B9.9. Revísalos antes de usar el documento. Venían en tu formulario: B9.9."
    ) in resp.text
