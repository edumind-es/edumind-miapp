/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { acknowledgeEngine } from "./engine-preference";
import { generatorService } from "./generator-service";

describe("envío al servidor", () => {
    const fetchMock = vi.fn(async () => new Response("Texto generado"));

    beforeEach(() => {
        localStorage.clear();
        fetchMock.mockClear();
        vi.stubGlobal("fetch", fetchMock);
    });
    afterEach(() => vi.unstubAllGlobals());

    it("sin aviso aceptado no sale ninguna petición", async () => {
        for (const provider of ["edumind", "chatgpt", "ollama"]) {
            await expect(
                generatorService.generateIdea({ provider, api_key: "clave" }, () => undefined)
            ).rejects.toThrow("acepta el aviso");
        }
        expect(fetchMock).not.toHaveBeenCalled();
    });

    it("con el aviso aceptado se envía", async () => {
        acknowledgeEngine("edumind");
        let output = "";
        await generatorService.generateIdea({ provider: "edumind" }, (chunk) => { output += chunk; });
        expect(output).toBe("Texto generado");
        expect(fetchMock).toHaveBeenCalledTimes(1);
    });

    it("un 413 muestra el motivo del servidor y no salta al modelo local", async () => {
        acknowledgeEngine("edumind");
        const detalle = "El texto que se envía a la IA es demasiado largo para usarla sin cuenta: 9095 caracteres y el límite es 8000.";
        fetchMock.mockResolvedValueOnce(
            new Response(JSON.stringify({ detail: detalle }), { status: 413, headers: { "X-EDUMIND-FALLBACK": "webgpu,byok" } })
        );
        const trozos: string[] = [];
        await expect(
            generatorService.generateRubrics({ provider: "edumind" }, (chunk) => { trozos.push(chunk); })
        ).rejects.toThrow("demasiado largo para usarla sin cuenta");
        expect(trozos).toEqual([]); // ni aviso de fallback ni intento de WebGPU
    });
});
