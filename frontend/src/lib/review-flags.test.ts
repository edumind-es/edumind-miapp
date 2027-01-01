import { describe, expect, it } from "vitest";
import { detectReviewFlags } from "./content-format";

describe("detectReviewFlags", () => {
    it("lee requiere_revision_humana y la revisión curricular en salidas JSON", () => {
        const flags = detectReviewFlags(
            JSON.stringify({ respuesta: "x", requiere_revision_humana: true, _revision_curricular: { codigos_no_encontrados: ["CE9.9"] } })
        );
        expect(flags.humanReview).toBe(true);
        expect(flags.unknownCurriculumCodes).toEqual(["CE9.9"]);
    });
    it("lee la línea de revisión curricular en texto plano", () => {
        const flags = detectReviewFlags(
            "Sesión...\n\n[Revisión curricular]: códigos citados que no existen en la matriz galicia/primaria/educacion-fisica/5o: CE8.7, B7.4. Revísalos antes de usar el documento.\n"
        );
        expect(flags.humanReview).toBe(false);
        expect(flags.unknownCurriculumCodes).toEqual(["CE8.7", "B7.4"]);
    });
    it("lee los códigos sin contrastar cuando no se eligió currículo (JSON)", () => {
        const flags = detectReviewFlags(
            JSON.stringify({
                titulo: "x",
                requiere_revision_humana: true,
                _revision_curricular: {
                    contrastado: false,
                    motivo: "No se ha elegido currículo: los códigos no están contrastados.",
                    codigos_no_contrastados: ["CC.LL.L.3.2"],
                },
            })
        );
        expect(flags.humanReview).toBe(true);
        expect(flags.unknownCurriculumCodes).toEqual([]);
        expect(flags.uncontrastedCurriculumCodes).toEqual(["CC.LL.L.3.2"]);
        expect(flags.uncontrastedReason).toBe("No se ha elegido currículo: los códigos no están contrastados.");
    });
    it("lee los códigos sin contrastar en texto plano", () => {
        const flags = detectReviewFlags(
            "Sesión...\n\n[Revisión curricular]: No se ha elegido currículo: los códigos no están contrastados. Códigos sin contrastar: CE1.1, CE8.7. Revísalos antes de usar el documento.\n"
        );
        expect(flags.unknownCurriculumCodes).toEqual([]);
        expect(flags.uncontrastedCurriculumCodes).toEqual(["CE1.1", "CE8.7"]);
        expect(flags.uncontrastedReason).toBe("No se ha elegido currículo: los códigos no están contrastados.");
    });
    it("separa los códigos que escribió el docente, en JSON y en texto plano", () => {
        const json = detectReviewFlags(
            JSON.stringify({ _revision_curricular: { codigos_no_encontrados: ["CC.LL.L.3.2", "CE9.9"], codigos_del_formulario: ["CE9.9"] } })
        );
        const texto = detectReviewFlags(
            "Sesión\n\n[Revisión curricular]: revisión humana necesaria. Códigos que no están en el currículo elegido, matriz galicia/primaria/educacion-fisica/5o: CC.LL.L.3.2, CE9.9. Revísalos antes de usar el documento. Venían en tu formulario: CE9.9.\n"
        );
        for (const flags of [json, texto]) {
            expect(flags.unknownCurriculumCodes).toEqual(["CC.LL.L.3.2", "CE9.9"]);
            expect(flags.formCurriculumCodes).toEqual(["CE9.9"]);
        }
    });
    it("no marca nada en una salida limpia", () => {
        expect(detectReviewFlags("Todo correcto con CE1.1")).toEqual({ humanReview: false, unknownCurriculumCodes: [] });
    });
});
