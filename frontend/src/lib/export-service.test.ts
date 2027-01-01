import { describe, expect, it } from "vitest";
import { safeFilename } from "./export-service";

describe("safeFilename", () => {
    it.each([
        ["aplicación_normativa_galicia", "aplicacion_normativa_galicia"],
        ["Situación — 4.º: el año y la cigüeña", "Situacion_4.o_el_ano_y_la_ciguena"],
        ["../../etc/«x»", ".._.._etc_x"],
        ["¿?", "documento"],
        ["", "documento"],
    ])("%s → %s", (titulo, esperado) => {
        expect(safeFilename(titulo)).toBe(esperado);
    });
});
