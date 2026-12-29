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
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { authFetch } from "@/lib/auth-client";
import Chat from "./Chat";

vi.mock("@/lib/auth-client", () => ({ authFetch: vi.fn() }));

beforeEach(() => {
    localStorage.clear();
    Element.prototype.scrollIntoView = vi.fn();
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    vi.mocked(authFetch).mockReset();
    vi.mocked(authFetch).mockImplementation(async () => new Response("", { status: 503 }));
});
afterEach(cleanup);

it("el chat no envía el mensaje a un motor remoto sin aviso aceptado", async () => {
    localStorage.setItem("edumind_engine", "edumind");
    render(<MemoryRouter><Chat /></MemoryRouter>);

    fireEvent.change(screen.getAllByRole("textbox").at(-1)!, { target: { value: "Texto privado" } });
    fireEvent.click(screen.getByRole("button", { name: "Enviar" }));

    expect(await screen.findByText(/acepta el aviso/)).toBeTruthy();
    expect(vi.mocked(authFetch).mock.calls.some(([url]) => String(url).includes("/chat/completions"))).toBe(false);
});
