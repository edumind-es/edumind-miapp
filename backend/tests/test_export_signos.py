#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

"""Las exportaciones salen siempre, y el PDF conserva los signos corrientes del español."""

from io import BytesIO
import json
import shutil
import subprocess

import fitz
import pytest
from docx import Document

from app.core.rate_limit import limiter

SIGNOS = "—–“”‘’…€≥•→«»ñÁüçº½☐✓"
FORMATOS = ("pdf", "docx", "html", "txt")


@pytest.fixture(autouse=True)
def _sin_limite_de_peticiones():
    previo, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previo


@pytest.fixture
def exportar(client, api_v1_prefix):
    def _exportar(formato: str, **datos):
        # Con el cuerpo ya codificado se pueden mandar también medios emojis («\ud83d»).
        resp = client.post(f"{api_v1_prefix}/export/{formato}", content=json.dumps(datos))
        assert resp.status_code == 200, (formato, datos)
        return resp.content

    return _exportar


def _texto_pdf(pdf: bytes) -> str:
    """Texto con pdftotext; donde no esté instalado (CI), con PyMuPDF."""
    if shutil.which("pdftotext"):
        return subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True, check=True).stdout.decode()
    with fitz.open(stream=pdf) as documento:
        return "".join(pagina.get_text() for pagina in documento)


def _fuentes_por_texto(pdf: bytes) -> dict[str, str]:
    with fitz.open(stream=pdf) as documento:
        return {
            tramo["text"].strip(): tramo["font"]
            for pagina in documento
            for bloque in pagina.get_text("dict")["blocks"]
            for linea in bloque.get("lines", [])
            for tramo in linea["spans"]
        }


@pytest.mark.parametrize("signo", SIGNOS)
def test_pdf_escribe_el_signo_en_contenido_y_titulo(exportar, signo):
    assert f"antes {signo} después" in _texto_pdf(exportar("pdf", content=f"antes {signo} después"))
    assert f"Título {signo} final" in _texto_pdf(exportar("pdf", title=f"Título {signo} final", content="texto"))


@pytest.mark.parametrize("formato", FORMATOS)
@pytest.mark.parametrize(
    "dificil", ["Hola 😀 👨‍👩‍👧 🇪🇸 ✅", "中文", "مرحبا", "a\x0bb\x01\x00", "a\x0cb", "\ud83d", "&#1;&#12;", "\t", ""]
)
def test_ningun_formato_falla_con_signos_dificiles(exportar, formato, dificil):
    exportar(formato, content=dificil, title=dificil, filename=dificil)


def test_pdf_quita_emojis_y_marca_las_letras_que_no_tiene(exportar):
    texto = _texto_pdf(exportar("pdf", title="Juegos 🏃 3.º", content="Salta 👨‍👩‍👧 alto\n中文 fin\nacción"))
    assert "Juegos" in texto and "3.º" in texto
    assert "Salta" in texto and "alto" in texto
    assert "□□ fin" in texto
    assert "acción" in texto
    assert "?" not in texto


def test_pdf_pone_en_negrita_los_mismos_encabezados_que_word(exportar):
    contenido = "ANÁLISIS DEL CASO\nTexto corriente.\n1. MEDIDAS\n- VIÑETA EN MAYÚSCULAS\n2027"
    fuentes = _fuentes_por_texto(exportar("pdf", content=contenido))
    en_negrita = [texto for texto, fuente in fuentes.items() if "Bold" in fuente]
    word = Document(BytesIO(exportar("docx", content=contenido)))
    encabezados = [p.text for p in word.paragraphs if p.style.name.startswith("Heading")]
    assert en_negrita == encabezados == ["ANÁLISIS DEL CASO", "1. MEDIDAS"]


def test_pdf_largo_en_espanol_conserva_el_texto_y_pesa_poco(exportar):
    parrafo = (
        "El equipo docente —reunido el 12 de enero— acordó «medidas graduadas»: “escuchar antes de sancionar”… "
        "Si la falta se repite ≥ 3 veces → se informa a la familia; el coste (15 €) lo asume el centro."
    )
    contenido = "\n\n".join(f"APARTADO {n}\n\n{parrafo}\n• Responsable: tutoría – 6.º A" for n in range(1, 151))
    pdf = exportar("pdf", title="Supuesto práctico — convivencia", content=contenido)
    texto = " ".join(_texto_pdf(pdf).split())
    assert texto.count(parrafo) >= 100  # el resto queda partido por un salto de página
    assert texto.count("• Responsable: tutoría – 6.º A") == 150
    assert "APARTADO 150" in texto
    assert len(pdf) < 300_000


def test_nombre_del_fichero_sin_tildes_pero_legible():
    from app.api.v1.export import _safe_filename

    assert _safe_filename("aplicación_normativa_galicia", "pdf") == "aplicacion_normativa_galicia.pdf"
    assert _safe_filename("Situación — 4.º: el año", "docx") == "Situacion_4.o_el_ano.docx"
    assert _safe_filename('a"b\r\nc', "txt") == "a_b_c.txt"
    assert _safe_filename("¿?", "pdf") == "documento.pdf"
