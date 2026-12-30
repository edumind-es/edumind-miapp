/*
 * Copyright (C) 2024-2025 EDUmind - Los Mundos Edufis
 * Author: Luis Vilela Acuña
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */

import { useState } from "react";
import { GeneratorLayout } from "@/layouts/GeneratorLayout";
import { generatorService } from "@/lib/generator-service";
import { EngineSelector } from "@/components/EngineSelector";
import { EDUCATION_LEVELS } from "@/lib/education-levels";
import { ContextualFields, type ContextualData } from "@/components/ContextualFields";
import { PedagogicalModelSelector } from "@/components/PedagogicalModelSelector";
import { NEAEDetailedSelector } from "@/components/NEAESelector";
import { useGeneratorRequest } from "@/hooks/useGeneratorRequest";
import { getModelDisplayName } from "@/lib/pedagogical-models";
import { formatNEAEForPrompt, type NEAECase } from "@/lib/neae";
import { getInitialEngine } from "@/lib/engine-preference";
import { CurriculumMatrixSelector } from "@/components/CurriculumMatrixSelector";
import { useTeacherProfile } from "@/hooks/useTeacherProfile";
import type { MatrizCurricularRef } from "@/lib/curriculum-service";

export default function SituationTool() {
    const { output, loading, error, runGeneration, retryLast, cancelGeneration } = useGeneratorRequest();
    const [engine, setEngine] = useState(getInitialEngine);
    const [apiKey, setApiKey] = useState("");
    const [matriz, setMatriz] = useState<MatrizCurricularRef | null>(null);

    const [formData, setFormData] = useState({
        curso: "3º ESO",
        etapa_educativa: "ESO",
        modelo_pedagogico: "constructivista",
        modelo_pedagogico_custom: "",
        tipo_tarea: "Proyecto de investigación",
        estilo_ensenanza: "Delegador",
        contenidos: "",
        objetivos: "",
        criterios_evaluacion: "",
        temporalizacion: "3",
        tipo_temporalizacion: "semanas"
    });

    // Perfil docente: el curso habitual prellena el formulario una sola vez si el docente no ha escrito nada
    // (ajuste de estado durante el render, sin efecto).
    const teacherProfile = useTeacherProfile();
    const [cursoPerfilAplicado, setCursoPerfilAplicado] = useState<string | null>(null);
    if (teacherProfile?.curso && cursoPerfilAplicado !== teacherProfile.curso) {
        setCursoPerfilAplicado(teacherProfile.curso);
        if (!formData.curso) setFormData({ ...formData, curso: teacherProfile.curso });
    }

    const [neaeCases, setNeaeCases] = useState<NEAECase[]>([]);
    const [contextualData, setContextualData] = useState<ContextualData>({});

    // El backend exige criterios de evaluación y contenidos, y este formulario solo los recoge
    // de «Currículo oficial»: se pide aquí en vez de dejar que falle la generación.
    const faltaCurriculo = !matriz?.criterios?.length || !matriz?.saberes?.length;
    const [avisoCurriculo, setAvisoCurriculo] = useState(false);

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (faltaCurriculo) {
            setAvisoCurriculo(true);
            return;
        }
        await runGeneration((onChunk, options) =>
            generatorService.generateSituation({
                ...formData,
                matriz_curricular: matriz ?? undefined,
                modelo_pedagogico: getModelDisplayName(formData.modelo_pedagogico, formData.modelo_pedagogico_custom),
                casos_neae: formatNEAEForPrompt(neaeCases),
                ...contextualData,
                provider: engine,
                api_key: apiKey
            }, onChunk, options)
        );
    };

    return (
        <GeneratorLayout
            title="Situación de Aprendizaje"
            description="Diseña situaciones de aprendizaje completas adaptadas a la LOMLOE."
            isServerLoading={loading && engine === "edumind"}
            serverEstimatedTime={120}
            serverModelType="quality"
            errorMessage={error}
            onRetry={retryLast}
            isLoading={loading}
            onCancel={cancelGeneration}
            // Sin salida real, el rótulo de espera no cuenta como resultado
            outputText={output}
            preview={
                <div className="lam-prose">
                    {!output && !loading && <span className="text-ink-3">Esperando generación...</span>}
                    {output && <div className="whitespace-pre-wrap">{output}</div>}
                </div>
            }
        >
            <form onSubmit={handleSubmit} className="space-y-6">
                <EngineSelector currentEngine={engine} onSelect={setEngine} apiKey={apiKey} onApiKeyChange={setApiKey} />

                <CurriculumMatrixSelector value={matriz} onChange={setMatriz} />
                <p
                    role={avisoCurriculo && faltaCurriculo ? "alert" : undefined}
                    className={`-mt-4 text-[12px] leading-snug ${avisoCurriculo && faltaCurriculo ? "text-alert" : "text-ink-2"}`}
                >
                    Obligatorio: elige tu currículo y marca al menos un criterio de evaluación y un saber básico.
                </p>

                <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                        <label className="lam-label" htmlFor="situation-tempo-numero">Tempo. (Número)</label>
                        <input id="situation-tempo-numero" type="number" className="lam-input"
                            placeholder="Ej: 3"
                            value={formData.temporalizacion} onChange={e => setFormData({ ...formData, temporalizacion: e.target.value })} />
                    </div>
                    <div className="space-y-2">
                        <label className="lam-label" htmlFor="situation-unidad">Unidad</label>
                        <select id="situation-unidad" className="lam-input"
                            value={formData.tipo_temporalizacion} onChange={e => setFormData({ ...formData, tipo_temporalizacion: e.target.value })}>
                            <option value="sesiones">Sesiones</option>
                            <option value="semanas">Semanas</option>
                            <option value="trimestres">Trimestres</option>
                        </select>
                    </div>
                </div>

                <div className="grid grid-cols-2 gap-4">
                    <div className="space-y-2">
                        <label className="lam-label" htmlFor="situation-curso">Curso</label>
                        <select id="situation-curso" className="lam-input"
                            value={formData.curso} onChange={e => setFormData({ ...formData, curso: e.target.value })}>
                            <option value="">Selecciona un curso</option>
                            {EDUCATION_LEVELS.map((level) => (
                                <optgroup key={level.stage} label={level.stage}>
                                    {level.courses.map((course) => (
                                        <option key={course} value={course}>{course}</option>
                                    ))}
                                </optgroup>
                            ))}
                        </select>
                    </div>
                    <div className="space-y-2">
                        <label className="lam-label" htmlFor="situation-etapa">Etapa</label>
                        <select id="situation-etapa" className="lam-input"
                            value={formData.etapa_educativa} onChange={e => setFormData({ ...formData, etapa_educativa: e.target.value })}>
                            {EDUCATION_LEVELS.map((level) => (
                                <option key={level.stage} value={level.stage}>{level.stage}</option>
                            ))}
                        </select>
                    </div>
                </div>

                <PedagogicalModelSelector
                    value={formData.modelo_pedagogico}
                    customValue={formData.modelo_pedagogico_custom}
                    onChange={(model, custom) => setFormData({
                        ...formData,
                        modelo_pedagogico: model,
                        modelo_pedagogico_custom: custom || ""
                    })}
                />

                <div className="space-y-2">
                    <label className="lam-label" htmlFor="situation-objetivos-y-contenidos-clave">Objetivos y Contenidos Clave</label>
                    <textarea id="situation-objetivos-y-contenidos-clave" className="lam-input h-24 resize-none"
                        placeholder="Describe brevemente los objetivos..."
                        value={formData.objetivos} onChange={e => setFormData({ ...formData, objetivos: e.target.value })} required />
                </div>

                <NEAEDetailedSelector
                    cases={neaeCases}
                    onChange={setNeaeCases}
                />

                {/* Contextual Fields */}
                <ContextualFields data={contextualData} onChange={setContextualData} />

                <button type="submit" disabled={loading} className="lam-btn lam-btn-block">
                    {loading && <span className="font-mono" aria-hidden="true">···</span>} Generar Situación
                </button>
            </form>
        </GeneratorLayout>
    );
}
