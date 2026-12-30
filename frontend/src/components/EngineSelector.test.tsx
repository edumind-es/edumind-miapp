/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

import { useState } from "react";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { authFetch } from "@/lib/auth-client";
import { detectDeviceCapability } from "@/lib/device-capability";

vi.mock("@/lib/auth-client", () => ({ authFetch: vi.fn() }));
vi.mock("@/lib/device-capability", () => ({ detectDeviceCapability: vi.fn() }));

const CATALOG = [
    { id: "webgpu", name: "Tu dispositivo", color: "", desc: "Local", enabled: true, is_default: true, processing: "device" },
    { id: "edumind", name: "Nube EDUmind", color: "", desc: "Gestionado", enabled: true, processing: "edumind" },
    { id: "chatgpt", name: "ChatGPT", color: "", desc: "Externo", enabled: true, requires_api_key: true, processing: "third_party" },
];

// Los avisos aceptados también viven en memoria: módulos nuevos en cada prueba.
async function renderSelector(initial: string) {
    vi.resetModules();
    const { EngineSelector } = await import("./EngineSelector");
    const onSelect = vi.fn();
    function Host() {
        const [engine, setEngine] = useState(initial);
        return (
            <>
                <output data-testid="engine">{engine}</output>
                <EngineSelector
                    currentEngine={engine}
                    onSelect={(id) => {
                        onSelect(id);
                        setEngine(id);
                    }}
                    apiKey=""
                    onApiKeyChange={() => undefined}
                />
            </>
        );
    }
    render(<Host />);
    await waitFor(() => expect(authFetch).toHaveBeenCalledWith("/config/engines"));
    return onSelect;
}

function mockDevice(hasWebGpu: boolean) {
    vi.mocked(detectDeviceCapability).mockReturnValue({
        hasWebGpu,
        deviceMemoryGb: 8,
        hardwareConcurrency: 8,
        isLikelyLowEnd: false,
    });
}

describe("EngineSelector", () => {
    beforeEach(() => {
        localStorage.clear();
        vi.mocked(authFetch).mockReset();
        vi.mocked(authFetch).mockImplementation(async (input) =>
            input === "/config/engines" ? new Response(JSON.stringify(CATALOG)) : new Response("", { status: 403 })
        );
    });
    afterEach(cleanup);

    it("sin WebGPU pide aceptar el aviso antes de saltar a la nube", async () => {
        mockDevice(false);
        const onSelect = await renderSelector("webgpu");

        const dialog = await screen.findByRole("dialog");
        expect(dialog.textContent).toContain("Nube EDUmind");
        expect(dialog.textContent).toContain("WebGPU no disponible");
        expect(onSelect).not.toHaveBeenCalled();

        fireEvent.click(dialog.querySelectorAll("button")[1]);
        await waitFor(() => expect(screen.getByTestId("engine").textContent).toBe("edumind"));
        expect(JSON.parse(localStorage.getItem("edumind_engine_ack") ?? "[]")).toEqual(["edumind"]);
        expect(screen.queryByRole("dialog")).toBeNull();
    });

    it("si se rechaza el salto, no cambia de motor ni vuelve a preguntar", async () => {
        mockDevice(false);
        const onSelect = await renderSelector("webgpu");
        fireEvent.click((await screen.findByRole("dialog")).querySelectorAll("button")[0]);

        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
        expect(onSelect).not.toHaveBeenCalled();
        expect(screen.getByTestId("engine").textContent).toBe("webgpu");
        expect(localStorage.getItem("edumind_engine_ack")).toBeNull();
    });

    it("con el aviso ya aceptado salta sin preguntar", async () => {
        mockDevice(false);
        localStorage.setItem("edumind_engine_ack", JSON.stringify(["edumind"]));
        await renderSelector("webgpu");
        await waitFor(() => expect(screen.getByTestId("engine").textContent).toBe("edumind"));
        expect(screen.queryByRole("dialog")).toBeNull();
    });

    it("un motor recordado sin aviso aceptado también lo pide", async () => {
        mockDevice(true);
        await renderSelector("chatgpt");
        expect((await screen.findByRole("dialog")).textContent).toContain("ChatGPT");
    });

    it("conserva el motor recordado mientras carga el catálogo", async () => {
        mockDevice(true);
        localStorage.setItem("edumind_engine_ack", JSON.stringify(["edumind"]));
        const onSelect = await renderSelector("edumind");
        await screen.findByText("Nube EDUmind");
        expect(onSelect).not.toHaveBeenCalled();
    });

    it("con WebGPU y sin elección previa no pregunta nada", async () => {
        mockDevice(true);
        const onSelect = await renderSelector("webgpu");
        await screen.findByText("Tu dispositivo");
        expect(screen.queryByRole("dialog")).toBeNull();
        expect(onSelect).not.toHaveBeenCalled();
    });

    it("dentro de un formulario, abrir el selector o elegir motor no lo envía", async () => {
        mockDevice(true);
        vi.resetModules();
        const { EngineSelector } = await import("./EngineSelector");
        const onSubmit = vi.fn((e: { preventDefault: () => void }) => e.preventDefault());
        const onSelect = vi.fn();
        render(
            <form onSubmit={onSubmit}>
                <EngineSelector currentEngine="webgpu" onSelect={onSelect} apiKey="" onApiKeyChange={() => undefined} />
            </form>
        );
        await waitFor(() => expect(authFetch).toHaveBeenCalledWith("/config/engines"));

        // Botón «Cambiar»: abre el desplegable
        fireEvent.click(screen.getByText("Cambiar"));
        // Elegir un motor de la lista (pide aviso, pero tampoco debe enviar)
        fireEvent.click(await screen.findByText("Nube EDUmind"));
        // Botón «Cerrar»
        fireEvent.click(screen.getByText("Cerrar"));

        expect(onSubmit).not.toHaveBeenCalled();
        for (const button of Array.from(document.querySelectorAll("form button"))) {
            expect((button as HTMLButtonElement).type).toBe("button");
        }
    });
});
