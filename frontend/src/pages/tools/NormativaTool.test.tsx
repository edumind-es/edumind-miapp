/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import salidas from "@/lib/__fixtures__/salidas-estructuradas.json";
import { generatorService } from "@/lib/generator-service";
import { normativeService } from "@/lib/normative-retrieval";
import NormativaTool from "./NormativaTool";

vi.mock("@/components/EngineSelector", () => ({ EngineSelector: () => null }));

async function consultar(respuesta: string) {
    vi.spyOn(normativeService, "search").mockImplementation(async (query, page = 1) => ({
        query,
        results: [{ document_id: `d${page}`, title: `Fuente ${page}`, section_label: "s", content: "Texto", score: 9 }],
        context: "Ley 4/2011 art. 30",
        page,
        page_size: 5,
        total_pages: 2,
        total_results: 6,
        cache_hit: false,
    }) as Awaited<ReturnType<typeof normativeService.search>>);
    vi.spyOn(generatorService, "generateNormativa").mockImplementation(async (_payload, onChunk) => {
        onChunk(respuesta);
    });
    const vista = render(<MemoryRouter><NormativaTool /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Consulta sobre Convivencia"), { target: { value: "acoso" } });
    fireEvent.click(screen.getByRole("button", { name: "Buscar y responder" }));
    await screen.findByText("Fuente 1");
    return vista;
}

afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
});

describe("NormativaTool", () => {
    it("pinta la respuesta JSON por apartados y conserva fuentes y paginación", async () => {
        const { container } = await consultar(JSON.stringify(salidas.normativa));

        expect(await screen.findByText("Evidencias")).toBeTruthy();
        expect(screen.getByText(salidas.normativa.respuesta)).toBeTruthy();
        expect(container.querySelector(".lam-prose")?.textContent).not.toMatch(/[{}"]/);

        fireEvent.click(screen.getByRole("button", { name: "Siguiente →" }));
        expect(await screen.findByText("Fuente 2")).toBeTruthy();
        expect(screen.getByText("Página 2 de 2")).toBeTruthy();
        expect(screen.getByText("Evidencias")).toBeTruthy();
    });

    it("deja la respuesta en texto corriente tal cual", async () => {
        const texto = "Primero, la dirección abre el protocolo.\n\n- Plazo: 24 horas";
        const { container } = await consultar(texto);

        await vi.waitFor(() => expect(container.querySelector(".lam-prose .whitespace-pre-wrap")?.textContent).toBe(texto));
    });
});
