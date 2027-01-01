/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

// Salidas JSON del generador: lectura, rótulos y orden de los apartados. Los comparten la vista
// previa (FormattedContent) y el texto legible que se copia, edita y exporta.

import { cleanGeneratedText } from "./content-format";

export type StructuredValue =
    | string
    | number
    | boolean
    | null
    | StructuredValue[]
    | { [key: string]: StructuredValue };

export const NO_DATA_LABEL = "Sin dato relevante.";
export const NO_ITEMS_LABEL = "Sin elementos.";

export function parseStructuredContent(content: string): StructuredValue | null {
    const cleaned = cleanGeneratedText(content);
    if (!cleaned) return null;
    if (!cleaned.startsWith("{") && !cleaned.startsWith("[")) {
        return null;
    }

    try {
        const parsed = JSON.parse(cleaned) as StructuredValue;
        if (parsed && (Array.isArray(parsed) || typeof parsed === "object")) {
            return parsed;
        }
    } catch {
        return null;
    }

    return null;
}

// Rótulos con tilde para las claves de los esquemas JSON del backend (prompt_registry.py y la
// revisión curricular de generators.py). El resto se compone a partir de la propia clave.
const KEY_LABELS: Record<string, string> = {
    accion: "Acción",
    analisis: "Análisis",
    area: "Área",
    articulo: "Artículo",
    codigo_curricular: "Código curricular",
    codigos_del_formulario: "Códigos que venían en tu formulario",
    codigos_no_encontrados: "Códigos no encontrados",
    codigos_no_contrastados: "Códigos no contrastados",
    proximos_pasos: "Próximos pasos",
    puntuacion_global: "Puntuación global",
    razon: "Razón",
    requiere_revision_humana: "Requiere revisión humana",
    _revision_curricular: "Revisión curricular",
};

export function humanizeKey(key: string): string {
    const label = KEY_LABELS[key.trim().toLowerCase()];
    if (label) return label;
    return key
        .replace(/_/g, " ")
        .replace(/\s+/g, " ")
        .trim()
        .replace(/^\w/, (match) => match.toUpperCase());
}

export function isRenderablePrimitive(value: StructuredValue): value is string | number | boolean | null {
    return value === null || ["string", "number", "boolean"].includes(typeof value);
}

// Apartados con contenido, en el orden del JSON.
export function visibleEntries(value: { [key: string]: StructuredValue }): [string, StructuredValue][] {
    return Object.entries(value).filter(([, entryValue]) => {
        if (entryValue === null) return false;
        if (typeof entryValue === "string") return entryValue.trim().length > 0;
        if (Array.isArray(entryValue)) return entryValue.length > 0;
        if (typeof entryValue === "object") return Object.keys(entryValue).length > 0;
        return true;
    });
}

// Claves de control de la app: la pantalla las enseña, pero no son apartados del documento.
function isInternalKey(key: string): boolean {
    return key.startsWith("_") || key === "requiere_revision_humana";
}

function documentEntries(value: { [key: string]: StructuredValue }): [string, StructuredValue][] {
    return visibleEntries(value).filter(([key]) => !isInternalKey(key));
}

function primitiveToText(value: string | number | boolean | null): string {
    if (value === null) return NO_DATA_LABEL;
    if (typeof value === "boolean") return value ? "Sí" : "No";
    // Negritas y código en línea: la pantalla los pinta sin sus marcas.
    return String(value)
        .replace(/\r\n/g, "\n")
        .replace(/\*\*([^*]+)\*\*|`([^`]+)`/g, (_, bold?: string, code?: string) => bold ?? code ?? "")
        .trim();
}

// Campos de un subapartado: «Rótulo: valor». En una lista de fichas, el primero la encabeza.
function fieldsToLines(value: { [key: string]: StructuredValue }, leadFirst: boolean): string[] {
    return documentEntries(value).flatMap(([key, entryValue], index) => {
        const label = humanizeKey(key);
        if (isRenderablePrimitive(entryValue)) {
            const text = primitiveToText(entryValue);
            if (text.includes("\n")) return [`${label}:`, text];
            return [`${leadFirst && index === 0 ? "" : "- "}${label}: ${text}`];
        }
        return [`${label}:`, ...valueToLines(entryValue)];
    });
}

function valueToLines(value: StructuredValue): string[] {
    if (isRenderablePrimitive(value)) return [primitiveToText(value)];
    if (!Array.isArray(value)) return fieldsToLines(value, false);
    if (value.length === 0) return [NO_ITEMS_LABEL];
    if (value.every(isRenderablePrimitive)) {
        return value.map((item) => `- ${primitiveToText(item).replace(/\s*\n\s*/g, " ")}`);
    }
    return value.flatMap((item, index) => {
        const lines =
            isRenderablePrimitive(item) || Array.isArray(item) ? valueToLines(item) : fieldsToLines(item, true);
        return index > 0 ? ["", ...lines] : lines;
    });
}

/**
 * Documento de texto con los mismos apartados, rótulos y orden que la vista previa. Los títulos
 * van en mayúsculas y las listas con guion porque es lo que el exportador a Word del servidor
 * convierte en encabezados y viñetas (no interpreta Markdown). Devuelve null si no hay JSON
 * legible: entonces se usa el texto tal cual.
 */
export function structuredContentToText(content: string): string | null {
    const value = parseStructuredContent(content);
    if (value === null) return null;
    const sections =
        Array.isArray(value) || isRenderablePrimitive(value)
            ? [valueToLines(value).join("\n")]
            : documentEntries(value).map(
                  ([key, entryValue]) =>
                      `${humanizeKey(key).toLocaleUpperCase("es")}\n\n${valueToLines(entryValue).join("\n")}`
              );
    return sections.join("\n\n").trim() || null;
}
