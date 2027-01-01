import { describe, expect, it } from "vitest";
import salidas from "./__fixtures__/salidas-estructuradas.json";
import { humanizeKey, structuredContentToText } from "./structured-content";

const texto = (salida: unknown) => structuredContentToText(JSON.stringify(salida));

describe("structuredContentToText", () => {
    it("supuesto práctico", () => {
        expect(texto(salidas.case)).toBe(`ANÁLISIS

El supuesto plantea un grupo de 5.º de Primaria con 24 alumnos, dos de ellos con necesidades específicas de apoyo.

La clave está en la participación de todo el grupo.

PROPUESTA

Secuencia de seis sesiones de juegos cooperativos con roles rotatorios.

NORMATIVA CLAVE

- Decreto 155/2022, de Galicia: currículo de Primaria
- Criterio de evaluación CE9.9

RIESGOS

- Exclusión en los equipos
- Falta de tiempo para la reflexión final

ACCIONES PRIORITARIAS

- Definir los roles
- Preparar la rúbrica de observación

NIVEL CONFIANZA

0.82`);
    });

    it("defensa", () => {
        expect(texto(salidas.defense)).toBe(`VEREDICTO

Defensa sólida, con margen de mejora en la justificación normativa.

PUNTUACIÓN GLOBAL

7.5

FORTALEZAS

- Estructura clara
- Ejemplos reales de aula

MEJORAS

- Citar el artículo exacto
- Cerrar con una conclusión

NORMATIVA RECOMENDADA

- Ley Orgánica 3/2020 (LOMLOE)

PRÓXIMOS PASOS

- Ensayar con cronómetro
- Preparar dos preguntas del tribunal`);
    });

    it("informe de inspección: una ficha por actuación y sin apartados vacíos", () => {
        expect(texto(salidas.inspection_report)).toBe(`RESUMEN EJECUTIVO

El centro dispone de plan de convivencia, pero no consta su revisión anual.

HECHOS RELEVANTES

- Plan aprobado en 2023
- Sin acta de revisión en 2025

RIESGOS PRIORITARIOS

- Medidas correctoras sin respaldo documental

ACTUACIONES REQUERIDAS

Acción: Revisar y aprobar el plan de convivencia
- Responsable: Equipo directivo
- Plazo: 30 días
- Evidencia asociada: Acta del consejo escolar

Acción: Informar a las familias
- Responsable: Secretaría
- Plazo: 15 días

NORMATIVA RELEVANTE

- Ley 4/2011 de convivencia
- Decreto 8/2015`);
    });

    it("plan de refuerzo", () => {
        const salida = texto(salidas.reinforcement_plan);
        expect(salida).toContain(`ACTUACIONES

Acción: Taller manipulativo de fracciones
- Frecuencia: Dos sesiones por semana
- Responsable: Tutoría
- Evidencia esperada: Cuaderno de problemas

Acción: Apoyo entre iguales
- Frecuencia: Semanal`);
        expect(salida?.endsWith("ALERTAS\n\n- Valorar una evaluación psicopedagógica si no avanza")).toBe(true);
    });

    it("normativa", () => {
        expect(texto(salidas.normativa)).toContain(`EVIDENCIAS

Norma: Ley 4/2011
- Artículo: Artículo 30
- Razón: Define las medidas ante el acoso escolar

Norma: Decreto 8/2015`);
    });

    it.each(Object.entries(salidas))("%s: mismos apartados y orden que el JSON, sin sintaxis ni claves internas", (_, salida) => {
        const resultado = texto(salida) ?? "";
        const titulos = Object.entries(salida)
            .filter(([clave, valor]) => !clave.startsWith("_") && clave !== "requiere_revision_humana" && !(Array.isArray(valor) && !valor.length))
            .map(([clave]) => humanizeKey(clave).toLocaleUpperCase("es"));
        expect(resultado.split("\n").filter((linea) => titulos.includes(linea))).toEqual(titulos);
        expect(resultado).not.toMatch(/[{}"[\]_]|revisión (humana|curricular)/i);
    });

    it("devuelve null si no hay JSON legible o solo trae claves internas", () => {
        for (const crudo of ["", "## Título\nTexto", '{"analisis": "a medi', "{}", '{"requiere_revision_humana": true}']) {
            expect(structuredContentToText(crudo)).toBeNull();
        }
    });

    it("lee el JSON dentro de un bloque de código y conserva campos de varias líneas y valores anidados", () => {
        expect(structuredContentToText('```json\n{"respuesta": "Sí"}\n```')).toBe("RESPUESTA\n\nSí");
        expect(texto({ datos: { apto: true, horas: 0, nota: "Uno\nDos", temas: ["A\nB", null] } })).toBe(
            "DATOS\n\n- Apto: Sí\n- Horas: 0\nNota:\nUno\nDos\nTemas:\n- A B\n- Sin dato relevante."
        );
    });
});
