/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

const INTERNAL_LINE_PATTERNS = [
    /^\[sistema\]:/i,
    /^\[system instructions\]/i,
    /^instrucciones de formato:?$/i,
    /^documentación de referencia/i,
    /^rol específico:?$/i,
    /^recursos y herramientas edumind disponibles:?$/i,
    /^recursos externos recomendados:?$/i,
    /^contrato de calidad de respuesta \(obligatorio\):?$/i,
];

function stripInternalArtifacts(raw: string): string {
    let cleaned = (raw || "").replace(/\r\n/g, "\n");
    cleaned = cleaned.replace(/<think>[\s\S]*?<\/think>/gi, "");
    cleaned = cleaned.replace(/<\|[^|]+?\|>/g, "");
    cleaned = cleaned.replace(
        /^\s*Eres EDUmind,[\s\S]*?6\.\s*Cuando cites normativa, indica el documento de origen\s*/i,
        "",
    );

    const filteredLines = cleaned
        .split("\n")
        .filter((line) => !INTERNAL_LINE_PATTERNS.some((pattern) => pattern.test(line.trim())));

    return filteredLines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

export function stripSystemLines(raw: string): string {
    return stripInternalArtifacts(raw);
}

export function cleanGeneratedText(raw: string): string {
    const normalized = stripSystemLines(raw);
    if (!normalized) return "";

    const fencedMatch = normalized.match(/^```[a-zA-Z0-9_-]*\n([\s\S]*?)\n```$/);
    if (fencedMatch) {
        return fencedMatch[1].trim();
    }

    return normalized.trim();
}

export interface ReviewFlags {
    /** El modelo (salida JSON) ha marcado requiere_revision_humana. */
    humanReview: boolean;
    /** Códigos curriculares citados que no existen en la matriz oficial elegida. */
    unknownCurriculumCodes: string[];
    /** Códigos citados sin currículo contra el que contrastarlos (solo si los hay). */
    uncontrastedCurriculumCodes?: string[];
    /** Motivo que da el servidor para no haber podido contrastarlos. */
    uncontrastedReason?: string;
    /** De los códigos señalados, los que el docente ya había escrito en el formulario. */
    formCurriculumCodes?: string[];
}

// Avisos que el docente debe ver antes de usar una salida: revisión humana (campo de los
// esquemas JSON) y revisión curricular (códigos inventados, detectados por el servidor).
export function detectReviewFlags(raw: string): ReviewFlags {
    const flags: ReviewFlags = { humanReview: false, unknownCurriculumCodes: [] };
    const text = cleanGeneratedText(raw);
    if (!text) return flags;

    try {
        const parsed: unknown = JSON.parse(text);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
            const record = parsed as Record<string, unknown>;
            flags.humanReview = record.requiere_revision_humana === true;
            const revision = record._revision_curricular as
                | { codigos_no_encontrados?: unknown; codigos_no_contrastados?: unknown; codigos_del_formulario?: unknown; motivo?: unknown }
                | undefined;
            if (Array.isArray(revision?.codigos_no_encontrados)) {
                flags.unknownCurriculumCodes = revision.codigos_no_encontrados.filter(
                    (c): c is string => typeof c === "string"
                );
            }
            if (Array.isArray(revision?.codigos_no_contrastados) && revision.codigos_no_contrastados.length) {
                flags.uncontrastedCurriculumCodes = revision.codigos_no_contrastados.filter(
                    (c): c is string => typeof c === "string"
                );
                if (typeof revision.motivo === "string") flags.uncontrastedReason = revision.motivo;
            }
            if (Array.isArray(revision?.codigos_del_formulario) && revision.codigos_del_formulario.length) {
                flags.formCurriculumCodes = revision.codigos_del_formulario.filter(
                    (c): c is string => typeof c === "string"
                );
            }
            return flags;
        }
    } catch {
        // Texto plano: se busca la línea de revisión curricular añadida por el servidor
    }

    // Los códigos llevan puntos (CE1.1): se captura hasta el ". Revísalos" que cierra la frase.
    const match = text.match(/\[Revisión curricular\][^\n]*?matriz\s+\S+:\s*(.+?)\.\s*Rev[ií]salos/);
    if (match) {
        flags.unknownCurriculumCodes = match[1].split(",").map((c) => c.trim()).filter(Boolean);
    }
    // Sin currículo elegido: «[Revisión curricular]: <motivo> Códigos sin contrastar: A, B. Revísalos…»
    const sinContrastar = text.match(
        /\[Revisión curricular\]:\s*([^\n]*?)\s*Códigos sin contrastar:\s*(.+?)\.\s*Rev[ií]salos/
    );
    if (sinContrastar) {
        flags.uncontrastedCurriculumCodes = sinContrastar[2].split(",").map((c) => c.trim()).filter(Boolean);
        if (sinContrastar[1]) flags.uncontrastedReason = sinContrastar[1];
    }
    const delFormulario = text.match(/\[Revisión curricular\][^\n]*Venían en tu formulario:\s*([^\n]+?)\.\s*$/m);
    if (delFormulario) {
        flags.formCurriculumCodes = delFormulario[1].split(",").map((c) => c.trim()).filter(Boolean);
    }
    return flags;
}

// Qué se le dice al docente de los códigos señalados: lo que él escribió no se llama inventado.
export function describeCodeOrigin(codes: string[], fromForm: string[] = []): string {
    const invented = codes.filter((code) => !fromForm.includes(code));
    if (!fromForm.length) return "Pueden ser inventados:";
    if (!invented.length) return "Venían en tu formulario:";
    return `Venían en tu formulario: ${fromForm.join(", ")}. El resto pueden ser inventados:`;
}

export function isJsonDocument(text: string): boolean {
    try {
        const parsed: unknown = JSON.parse(text);
        return Boolean(parsed) && typeof parsed === "object" && !Array.isArray(parsed);
    } catch {
        return false;
    }
}

// Línea final para lo que se copia y exporta a partir de una salida JSON con _revision_curricular.
// Las salidas de texto plano ya traen del servidor su «[Revisión curricular]»: ahí devuelve "".
export function buildReviewNote(raw: string): string {
    if (!isJsonDocument(cleanGeneratedText(raw))) return "";
    const flags = detectReviewFlags(raw);
    const uncontrasted = flags.uncontrastedCurriculumCodes ?? [];
    const codes = uncontrasted.length ? uncontrasted : flags.unknownCurriculumCodes;
    if (!codes.length) return "";

    let reason = "no están en el currículo elegido";
    if (uncontrasted.length) {
        // «No se ha elegido currículo: los códigos no están contrastados.» -> «no se ha elegido currículo»
        const short = (flags.uncontrastedReason ?? "").split(":")[0].trim().replace(/\.$/, "");
        reason = short ? short.charAt(0).toLowerCase() + short.slice(1) : "sin contrastar con un currículo";
    }
    const fromForm = codes.filter((code) => flags.formCurriculumCodes?.includes(code));
    const origin = !fromForm.length
        ? ""
        : fromForm.length === codes.length
          ? " Ya venían escritos en el formulario."
          : ` Ya venían escritos en el formulario: ${fromForm.join(", ")}.`;
    return `Códigos por revisar (${reason}): ${codes.join(", ")}.${origin}`;
}

export function removeReviewNote(text: string, note: string): string {
    return note && text.endsWith(note) ? text.slice(0, -note.length).trimEnd() : text;
}
