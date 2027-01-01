#
# Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
# Author: Luis Vilela Acuña
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#

"""
Extracción de códigos con forma curricular de un texto.

No decide si un código es válido (eso lo hace CurriculumMatrixService contra la matriz):
solo separa lo que parece un código curricular de lo que se sabe que no lo es (niveles de
idioma, descriptores operativos oficiales, normas, tamaños de papel, versiones...).
Ante la duda, el token se devuelve: un aviso de más molesta, uno de menos engaña.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

# Descriptores operativos del perfil de salida (RD 157/2022, 217/2022 y 243/2022): son
# oficiales en todo el Estado aunque la matriz no los traiga. CMCCTE es la sigla de STEM en
# algunos perfiles del índice. CE1-CE3 (emprendedora) se tratan aparte: chocan con
# «competencia específica».
_RANGOS_DESCRIPTORES = {"CCL": 5, "CP": 3, "STEM": 5, "CMCCTE": 5, "CD": 5, "CPSAA": 5, "CC": 4, "CCEC": 4}
DESCRIPTORES_OFICIALES = {f"{sigla}{n}" for sigla, tope in _RANGOS_DESCRIPTORES.items() for n in range(1, tope + 1)} | {
    "CPSAA1.1", "CPSAA1.2", "CPSAA3.1", "CPSAA3.2", "CCEC3.1", "CCEC3.2", "CCEC4.1", "CCEC4.2",
}  # fmt: skip

# Familias que se reconocen aunque el código no lleve puntos (CE9, OBJ4, CCL9)
_FAMILIAS_COMUNES = {"CE", "OBJ", "OBX", *_RANGOS_DESCRIPTORES}

# Siglas que acompañan a números con puntos y no son currículo
_NO_CURRICULAR = {
    "ART", "BOE", "CAP", "CSS", "DIN", "FIG", "GPT", "HDMI", "HTML", "HTTP", "ISO", "NUM",
    "PAG", "PDF", "TEL", "TLS", "UNE", "USB", "UTF", "WCAG", "WIFI",
}  # fmt: skip

# Mayúsculas a propósito: los códigos oficiales van así y no se confunden con «v1.2» ni palabras.
# Cada segmento empieza por punto, de modo que el patrón no tiene retrocesos ambiguos.
_TOKEN = re.compile(
    r"(?<![^\W_])"
    r"(?:(?:CE|OBJ|OBX)\.?[ \u00a0]\d+|[A-ZÑ]{1,6}(?:-?\d+)?)"  # CE 9, CE9, CE-9, B
    r"(?:\.(?:\d+|[A-ZÑ]{1,5}\d*))*"  # .1, .LL, .A1
    r"(?:\.?[a-z])?"  # 8.2.b
    r"(?![^\W_]|\.\d)"
)
_NUMERO = r"\d{1,2}(?:\.\d{1,2}){1,2}(?:\.[a-z])?(?![^\W_]|\.\d|,\d|/\d|\s*(?:%|€|punt|pto|pts|horas?\b|h\b|min|cm\b|km\b|m\b|kg\b))"
_CORTO = r"[A-ZÑ]{1,6}-?\d{1,2}(?![^\W_]|\.\d)"
_SUELTO = f"(?:{_NUMERO}|{_CORTO})"
# Tras «criterio», «saber» o «competencia específica» también cuentan «9.9» y «SB3»
_TRAS_PALABRA = re.compile(
    r"\b(?i:criterios?(?:\s+de\s+\w+)?|saber(?:es)?(?:\s+b[aáà]si[cq]\w*)?|compet[eè]nci\w+\s+espec[ií]fi\w+)"
    rf"[ \t:(]*({_SUELTO}(?:(?:\s*[,;/]\s*|\s+(?:y|e|o|i)\s+){_SUELTO})*)"
)
_TITULO_LISTA = re.compile(r"(?i)\b(?:criterios?\s+d['e]\s?\w+|saber(?:es|s)\s+b[aáà]si[cq]\w*)[^.]{0,40}$")
_VINETA = re.compile(rf"\s*[-•*–]\s*({_NUMERO})")

_NIVEL = r"[ABC][12](?:\.\d)?"
_ANTES_NIVEL = re.compile(
    rf"(?i:\b(?:nivel(?:es)?|level|MCERL?|CEFR))(?:\s+(?i:de|del|MCERL?|CEFR))*[\s:(]*(?:{_NIVEL}\+?(?:\s*[,/–-]\s*|\s+(?:y|o|a|e|al)\s+))*$"
)
_DESPUES_NIVEL = re.compile(r"(?i)\+?\s*\(?(?:del?\s+)?(?:MCER|CEFR|marco com[uú]n)")
_ANTES_PAPEL = re.compile(r"(?i)\b(?:DIN|folios?|papel|formato|tamaño|hojas?|cartulinas?)[\s-]+$")
_ANTES_VITAMINA = re.compile(r"(?i)\bvitaminas?\s+(?:B\d+\s*(?:,|y)\s*)*$")
_DESCRIPTOR_VECINO = r"(?:CCL|CP|STEM|CMCCTE|CD|CPSAA|CC|CCEC)\d(?:\.\d)?"
_SEPARADOR = r"(?:\s*[,;/·-]\s*|\s+[ye]\s+)"
_VACIOS = {"", "-", "–", "—", "n/a", "na", "no aplica", "no procede", "ninguno", "ninguna", "sin código", "sin codigo"}


def canonico(codigo: str) -> str:
    """Forma única de un código: «CE 1.1», «CE.1.1» y «ce1.1» son CE1.1."""
    return re.sub(r"(?<=[A-ZÑ])[.\-\s]+(?=\d)", "", codigo.strip().upper())


def _no_es_curricular(token: str, antes: str, despues: str) -> bool:
    """Lo que se sabe que no es un código del currículo elegido, por su valor o por su contexto."""
    forma = canonico(token)
    if all(parte in DESCRIPTORES_OFICIALES for parte in re.split(r"\.(?=[A-Z])", forma)):
        return True
    if re.match(r"/(?:19|20)\d\d", despues):  # D.155/2022, CE 1272/2008
        return True
    if re.fullmatch(_NIVEL, token) and (_ANTES_NIVEL.search(antes) or _DESPUES_NIVEL.match(despues)):
        return True
    if re.fullmatch(r"A[0-6]", token) and _ANTES_PAPEL.search(antes):
        return True
    if re.fullmatch(r"B\d+", token) and _ANTES_VITAMINA.search(antes):
        return True
    # CE1-CE3 dentro de una lista de descriptores («CCL1, STEM2, CE3»): competencia emprendedora
    return forma in {"CE1", "CE2", "CE3"} and bool(
        re.search(rf"\b{_DESCRIPTOR_VECINO}{_SEPARADOR}$", antes) or re.match(rf"{_SEPARADOR}{_DESCRIPTOR_VECINO}\b", despues)
    )


def _tiene_forma(token: str, familias: set[str]) -> bool:
    letras = re.match(r"[A-ZÑ]+", token).group(0)  # type: ignore[union-attr]
    numeros = re.findall(r"\d+", token)
    if not numeros or any(len(n) > 3 for n in numeros):
        return False  # sigla sin número, año, código postal, referencia del BOE
    if letras in familias and re.match(r"[A-ZÑ]+[.\-\s]*\d", token):
        return True
    if letras in _NO_CURRICULAR:
        return False
    segmentos_de_letras = len(re.findall(r"[A-ZÑ]+", token))
    return len(numeros) >= 2 or segmentos_de_letras >= 2


def extraer_codigos(texto: str, familias: Iterable[str] = ()) -> list[str]:
    """Códigos con forma curricular de un texto, en orden de aparición y sin repetir.

    `familias` son los prefijos propios de la matriz (B, CE, OBJ...): con ellos se admite
    además el código sin puntos (B7) y en minúsculas (ce9.9).
    """
    texto = re.sub(r"https?://\S+", lambda m: " " * len(m.group(0)), texto or "")
    propias = set(familias)
    hallados: list[tuple[int, str]] = []

    def anotar(inicio: int, token: str) -> None:
        fin = inicio + len(token)
        if not _no_es_curricular(token.upper(), texto[max(0, inicio - 60) : inicio], texto[fin : fin + 30]):
            hallados.append((inicio, token))

    for m in _TOKEN.finditer(texto):
        if _tiene_forma(m.group(0), propias | _FAMILIAS_COMUNES):
            anotar(m.start(), m.group(0))
    if propias:
        alternativas = "|".join(sorted(map(re.escape, propias), key=len, reverse=True))
        for m in re.finditer(rf"(?i)(?<![^\W_])(?:{alternativas})\d{{1,3}}(?:\.\d+)*(?![^\W_]|\.\d)", texto):
            if not m.group(0).isupper():
                hallados.append((m.start(), m.group(0).upper()))
    for m in _TRAS_PALABRA.finditer(texto):
        for suelto in re.finditer(_SUELTO, m.group(1)):
            anotar(m.start(1) + suelto.start(), suelto.group(0))
    en_lista = False
    posicion = 0
    for linea in texto.splitlines(keepends=True):
        vineta = _VINETA.match(linea)
        if en_lista and vineta:
            anotar(posicion + vineta.start(1), vineta.group(1))
        elif linea.strip() and not re.match(r"\s*[-•*–]", linea):
            en_lista = bool(_TITULO_LISTA.search(linea.strip()))
        posicion += len(linea)

    unicos: dict[str, str] = {}
    for _, token in sorted(hallados, key=lambda h: h[0]):
        unicos.setdefault(canonico(token), token)
    return list(unicos.values())


def _extraer_de_campo(valor: str, familias: Iterable[str]) -> list[str]:
    """Códigos del campo «codigo_curricular»: ahí todo es código, tenga la forma que tenga."""
    limpio = valor.strip()
    if limpio.lower().rstrip(".") in _VACIOS:
        return []
    # El prefijo hace que «9.9» y «SB3» se lean como códigos sueltos
    hallados = extraer_codigos(f"criterio {limpio}", familias)
    if hallados:
        return hallados
    partes = [p for p in re.split(r"[\s,;/()]+", limpio) if p]
    if all(canonico(p) in DESCRIPTORES_OFICIALES or p in {"CE1", "CE2", "CE3", "y", "e"} for p in partes):
        return []
    return [limpio[:60]]


def extraer_de_salida(salida: str, familias: Iterable[str] = ()) -> list[str]:
    """Códigos que cita una salida, sea texto plano o JSON.

    En JSON se recorren los valores ya descodificados: en crudo, un «\\nCE9.9» pega la «n»
    del salto de línea al código y lo esconde.
    """
    try:
        documento = json.loads(salida)
    except ValueError:
        return extraer_codigos(salida, familias)
    unicos: dict[str, str] = {}

    def recorrer(valor: Any, clave: str = "") -> None:
        if isinstance(valor, str):
            hallados = _extraer_de_campo(valor, familias) if clave == "codigo_curricular" else extraer_codigos(valor, familias)
            for codigo in hallados:
                unicos.setdefault(canonico(codigo), codigo)
        elif isinstance(valor, dict):
            for nombre, hijo in valor.items():
                recorrer(hijo, nombre)
        elif isinstance(valor, list):
            for hijo in valor:
                recorrer(hijo, clave)

    recorrer(documento)
    return list(unicos.values())


def aparece_en(codigo: str, texto: str) -> bool:
    """True si el texto (lo que tecleó el docente) contiene el código, escrito como sea."""
    forma = canonico(codigo)
    if re.search(rf"(?<![^\W_]){re.escape(forma)}(?![^\W_]|\.\d)", canonico(texto or "")):
        return True
    # «Criterio 9.9» en el formulario y «CE9.9» en la salida son el mismo código
    return forma.removeprefix("CE") in {canonico(c).removeprefix("CE") for c in extraer_codigos(texto)}
