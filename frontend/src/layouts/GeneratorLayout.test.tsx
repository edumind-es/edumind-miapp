/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 */

import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { authFetch } from "@/lib/auth-client";
import { exportService } from "@/lib/export-service";
import salidas from "@/lib/__fixtures__/salidas-estructuradas.json";
import { structuredContentToText } from "@/lib/structured-content";
import { GeneratorLayout } from "./GeneratorLayout";

vi.mock("@/lib/auth-client", () => ({ authFetch: vi.fn() }));

const RUBRICA_JSON = JSON.stringify({
    titulo: "Debate",
    niveles: ["Insuficiente", "Sobresaliente"],
    criterios: [{ criterio: "Argumenta", descriptores: ["No", "Sí"] }],
    requiere_revision_humana: true,
});
const TEXTO_PLANO = "Niveles de desempeño: Insuficiente · Sobresaliente\n\n1. ARGUMENTA";

const writeText = vi.fn(async (text: string) => { void text; });

function renderLayout(props: Partial<React.ComponentProps<typeof GeneratorLayout>>) {
    return render(
        <MemoryRouter>
            <GeneratorLayout
                title="Prueba"
                description="Descripción"
                preview={<div><button type="button">Botón propio</button><table><tbody><tr><td>Celda</td></tr></tbody></table></div>}
                {...props}
            >
                <form />
            </GeneratorLayout>
        </MemoryRouter>
    );
}

beforeEach(() => {
    writeText.mockClear();
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
});
afterEach(cleanup);

describe("GeneratorLayout con vista previa propia", () => {
    it("pinta el preview propio aunque haya resultado y copia el texto plano", () => {
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true, reviewSource: RUBRICA_JSON });

        expect(screen.getByRole("table")).toBeTruthy();
        expect(screen.getByRole("button", { name: "Botón propio" })).toBeTruthy();
        fireEvent.click(screen.getByRole("button", { name: "Copiar" }));
        expect(writeText).toHaveBeenCalledWith(TEXTO_PLANO);
    });

    it("lee el aviso de revisión humana del JSON crudo y no del texto plano", () => {
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true, reviewSource: RUBRICA_JSON });
        expect(screen.getByText(/pendiente de revisión humana/)).toBeTruthy();
        cleanup();
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true });
        expect(screen.queryByText(/pendiente de revisión humana/)).toBeNull();
    });

    it("«Editar texto» abre el texto plano y lo editado es lo que se copia y se ve", () => {
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true });

        fireEvent.click(screen.getByRole("button", { name: "Editar texto" }));
        expect(screen.queryByRole("table")).toBeNull();
        const area = screen.getByRole("textbox") as HTMLTextAreaElement;
        expect(area.value).toBe(TEXTO_PLANO);

        // Entrar y salir sin tocar nada devuelve la vista propia
        fireEvent.click(screen.getByRole("button", { name: "Vista previa" }));
        expect(screen.getByRole("table")).toBeTruthy();

        fireEvent.click(screen.getByRole("button", { name: "Editar texto" }));
        fireEvent.change(screen.getByRole("textbox"), { target: { value: "Texto corregido" } });
        fireEvent.click(screen.getByRole("button", { name: "Copiar" }));
        expect(writeText).toHaveBeenCalledWith("Texto corregido");

        fireEvent.click(screen.getByRole("button", { name: "Vista previa" }));
        expect(screen.queryByRole("table")).toBeNull();
        expect(screen.getByText("Texto corregido")).toBeTruthy();
    });

    it("sin salida real, el rótulo de espera se ve pero no se puede copiar ni exportar", () => {
        renderLayout({ outputText: "", preview: <span>Esperando generación...</span> });

        expect(screen.getByText("Esperando generación...")).toBeTruthy();
        for (const name of ["Copiar", "PDF", "Word", "HTML", "TXT", "Contribuir"]) {
            expect((screen.getByRole("button", { name }) as HTMLButtonElement).disabled).toBe(true);
        }
        expect(screen.queryByRole("button", { name: "Editar texto" })).toBeNull();
    });

    it("sin keepOwnPreview sigue mostrando el texto formateado (resto de herramientas)", () => {
        renderLayout({ outputText: "## Título\nTexto" });
        expect(screen.queryByRole("table")).toBeNull();
        expect(screen.getByText("Título")).toBeTruthy();
    });

    it("avisa de que los códigos no están contrastados cuando no se eligió currículo", () => {
        const sinCurriculo = JSON.stringify({
            ...JSON.parse(RUBRICA_JSON),
            _revision_curricular: {
                contrastado: false,
                motivo: "No se ha elegido currículo: los códigos no están contrastados.",
                codigos_no_contrastados: ["CC.LL.L.3.2"],
            },
        });
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true, reviewSource: sinCurriculo });

        const aviso = screen.getByText(/No se ha elegido currículo: los códigos no están contrastados\./);
        expect(aviso.textContent).toContain("Revisión humana necesaria");
        expect(aviso.textContent).toContain("CC.LL.L.3.2");
        // Un solo aviso: el genérico del modelo no se repite
        expect(screen.queryByText(/El modelo ha marcado esta salida/)).toBeNull();
    });

    it("con currículo elegido avisa una sola vez de los códigos ajenos y no llama inventado a lo que escribió el docente", () => {
        const conRevision = (revision: object) => JSON.stringify({ ...JSON.parse(RUBRICA_JSON), _revision_curricular: revision });
        renderLayout({ outputText: TEXTO_PLANO, keepOwnPreview: true, reviewSource: conRevision({ codigos_no_encontrados: ["CC.LL.L.3.2"] }) });
        expect(screen.getByText(/no están en el currículo elegido/).textContent).toContain(
            "Revisión humana necesaria. Hay códigos que no están en el currículo elegido: CC.LL.L.3.2. Pueden ser inventados: revísalos antes de usar el documento."
        );
        expect(screen.queryByText(/El modelo ha marcado esta salida/)).toBeNull();
        cleanup();

        renderLayout({
            outputText: TEXTO_PLANO,
            keepOwnPreview: true,
            reviewSource: conRevision({ codigos_no_encontrados: ["CE9.9"], codigos_del_formulario: ["CE9.9"] }),
        });
        const aviso = screen.getByText(/no están en el currículo elegido/).textContent;
        expect(aviso).toContain("Venían en tu formulario: revísalos");
        expect(aviso).not.toContain("inventados");
    });
});

describe("GeneratorLayout: los códigos por revisar viajan con el documento", () => {
    const REVISION = { ...JSON.parse(RUBRICA_JSON), _revision_curricular: { codigos_no_encontrados: ["CC.LL.L.3.2"] } };
    const CON_REVISION = JSON.stringify(REVISION);
    const NOTA = "Códigos por revisar (no están en el currículo elegido): CC.LL.L.3.2.";
    const pulsar = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
    const rubrica = { outputText: TEXTO_PLANO, keepOwnPreview: true, reviewSource: CON_REVISION };

    afterEach(() => vi.restoreAllMocks());

    it("la línea cierra lo copiado y los cuatro formatos, y la tabla sigue en pantalla", async () => {
        const envios = (["toTxt", "toHtml", "toDocx", "toPdf"] as const).map((m) => vi.spyOn(exportService, m).mockResolvedValue());
        renderLayout(rubrica);
        expect(screen.getByRole("table")).toBeTruthy();
        pulsar("Copiar");
        expect(writeText).toHaveBeenCalledWith(`${TEXTO_PLANO}\n\n${NOTA}`);
        for (const name of ["TXT", "HTML", "Word", "PDF"]) pulsar(name);
        for (const envio of envios) {
            await waitFor(() => expect(envio).toHaveBeenCalledTimes(1));
            expect(envio.mock.calls[0][0].content).toBe(`${TEXTO_PLANO}\n\n${NOTA}`);
        }
    });

    it("el docente la ve en «Editar texto» y puede borrarla", () => {
        renderLayout(rubrica);
        pulsar("Editar texto");
        const area = screen.getByRole("textbox") as HTMLTextAreaElement;
        expect(area.value.endsWith(NOTA)).toBe(true);
        fireEvent.change(area, { target: { value: TEXTO_PLANO } });
        pulsar("Vista previa");
        pulsar("Copiar");
        expect(writeText).toHaveBeenLastCalledWith(TEXTO_PLANO);
    });

    it("el texto plano con su «[Revisión curricular]» no se duplica", () => {
        const texto = "Sesión\n\n[Revisión curricular]: No se ha elegido currículo: los códigos no están contrastados. Códigos sin contrastar: CE1.1. Revísalos antes de usar el documento.";
        renderLayout({ outputText: texto });
        pulsar("Copiar");
        expect(writeText).toHaveBeenCalledWith(texto);
    });

    it("«Contribuir» envía lo mismo que antes, sin la línea", async () => {
        vi.mocked(authFetch).mockResolvedValue(new Response("{}", { status: 200 }));
        renderLayout(rubrica);
        pulsar("Contribuir");
        pulsar("Doy mi consentimiento y envío");
        await waitFor(() => expect(authFetch).toHaveBeenCalledTimes(1));
        const cuerpo = JSON.parse(String(vi.mocked(authFetch).mock.calls[0][1]?.body));
        expect(cuerpo.output).toBe(TEXTO_PLANO);
    });
});

describe("GeneratorLayout: una salida JSON se copia, edita y exporta como documento legible", () => {
    const JSON_CASO = JSON.stringify(salidas.case);
    const LEGIBLE = structuredContentToText(JSON_CASO) ?? "";
    const NOTA = "Códigos por revisar (no están en el currículo elegido): CE9.9.";
    const pulsar = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
    const editar = (cambio: (v: string) => string) => {
        pulsar("Editar texto");
        const area = screen.getByRole("textbox") as HTMLTextAreaElement;
        fireEvent.change(area, { target: { value: cambio(area.value) } });
        pulsar("Vista previa");
    };
    const contribuir = async () => {
        vi.mocked(authFetch).mockReset().mockResolvedValue(new Response("{}", { status: 200 }));
        pulsar("Contribuir");
        pulsar("Doy mi consentimiento y envío");
        await waitFor(() => expect(authFetch).toHaveBeenCalledTimes(1));
        return JSON.parse(String(vi.mocked(authFetch).mock.calls[0][1]?.body)).output;
    };

    afterEach(() => vi.restoreAllMocks());

    it("portapapeles y los cuatro formatos llevan el texto y la línea final; la pantalla sigue por apartados", async () => {
        const envios = (["toTxt", "toHtml", "toDocx", "toPdf"] as const).map((m) => vi.spyOn(exportService, m).mockResolvedValue());
        renderLayout({ outputText: JSON_CASO });
        expect(screen.getByText("Normativa clave")).toBeTruthy();
        expect(screen.getByText("Revisión curricular")).toBeTruthy();
        expect(screen.getByText(/Revisión humana necesaria/)).toBeTruthy();
        pulsar("Copiar");
        expect(writeText).toHaveBeenCalledWith(`${LEGIBLE}\n\n${NOTA}`);
        for (const name of ["TXT", "HTML", "Word", "PDF"]) pulsar(name);
        for (const envio of envios) {
            await waitFor(() => expect(envio).toHaveBeenCalledTimes(1));
            expect(envio.mock.calls[0][0].content).toBe(`${LEGIBLE}\n\n${NOTA}`);
        }
    });

    it("«Editar texto» abre el texto legible; lo editado se copia y el aviso de revisión no se pierde", () => {
        renderLayout({ outputText: JSON_CASO });
        editar((v) => {
            expect(v).toBe(`${LEGIBLE}\n\n${NOTA}`);
            return v.replace("Definir los roles", "Repartir los roles");
        });
        expect(screen.getByText("Repartir los roles")).toBeTruthy();
        expect(screen.getByText(/Revisión humana necesaria/)).toBeTruthy();
        pulsar("Copiar");
        expect(writeText).toHaveBeenLastCalledWith(`${LEGIBLE.replace("Definir", "Repartir")}\n\n${NOTA}`);
    });

    it("«Contribuir» envía el JSON original si no se edita el contenido, y lo editado si se edita", async () => {
        renderLayout({ outputText: JSON_CASO });
        expect(await contribuir()).toBe(JSON_CASO);
        cleanup();
        renderLayout({ outputText: JSON_CASO });
        editar((v) => v.replace(NOTA, ""));
        expect(await contribuir()).toBe(JSON_CASO);
        cleanup();
        renderLayout({ outputText: JSON_CASO });
        editar((v) => v.replace("Definir", "Repartir"));
        expect(await contribuir()).toBe(LEGIBLE.replace("Definir", "Repartir"));
    });

    it("un JSON incompleto y el texto plano se copian tal cual", () => {
        for (const crudo of [JSON_CASO.slice(0, 200), "## Sesión\n- Calentamiento"]) {
            renderLayout({ outputText: crudo });
            pulsar("Copiar");
            expect(writeText).toHaveBeenLastCalledWith(crudo);
            cleanup();
        }
    });
});
