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
import { useGeneratorRequest } from "@/hooks/useGeneratorRequest";
import { getInitialEngine } from "@/lib/engine-preference";
import { CurriculumMatrixSelector } from "@/components/CurriculumMatrixSelector";
import { useTeacherProfile } from "@/hooks/useTeacherProfile";
import type { MatrizCurricularRef } from "@/lib/curriculum-service";

export default function SessionTool() {
    const { output, loading, error, runGeneration, retryLast, cancelGeneration } = useGeneratorRequest();
    const [engine, setEngine] = useState(getInitialEngine);
    const [apiKey, setApiKey] = useState("");
    const [matriz, setMatriz] = useState<MatrizCurricularRef | null>(null);

    const [formData, setFormData] = useState({
        tema: "",
        curso: "",
        descripcion: ""
    });

    // Perfil docente: el curso habitual prellena el formulario una sola vez si el docente no ha escrito nada
    // (ajuste de estado durante el render, sin efecto).
    const teacherProfile = useTeacherProfile();
    const [cursoPerfilAplicado, setCursoPerfilAplicado] = useState<string | null>(null);
    if (teacherProfile?.curso && cursoPerfilAplicado !== teacherProfile.curso) {
        setCursoPerfilAplicado(teacherProfile.curso);
        if (!formData.curso) setFormData({ ...formData, curso: teacherProfile.curso });
    }

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        await runGeneration((onChunk, options) =>
            generatorService.generateSession({
                ...formData,
                matriz_curricular: matriz ?? undefined,
                provider: engine,
                api_key: apiKey
            }, onChunk, options)
        );
    };

    return (
        <GeneratorLayout
            title="Diseño de Sesiones"
            description="Planifica una sesión didáctica detallada paso a paso."
            errorMessage={error}
            onRetry={retryLast}
            isLoading={loading}
            onCancel={cancelGeneration}
            // Sin salida real, el rótulo de espera no cuenta como resultado
            outputText={output}
            preview={
                <div className="lam-prose">
                    {!output && !loading && <span className="text-ink-3">La sesión generada aparecerá aquí...</span>}
                    {output && <div className="whitespace-pre-wrap">{output}</div>}
                </div>
            }
        >
            <form onSubmit={handleSubmit} className="space-y-6">
                <EngineSelector currentEngine={engine} onSelect={setEngine} apiKey={apiKey} onApiKeyChange={setApiKey} />

                <CurriculumMatrixSelector value={matriz} onChange={setMatriz} />

                <div className="space-y-2">
                    <label className="lam-label" htmlFor="session-tema-o-contenido">Tema o Contenido</label>
                    <input id="session-tema-o-contenido" type="text" className="lam-input"
                        placeholder="Ej. Ecuaciones de primer grado, La Célula..."
                        value={formData.tema} onChange={e => setFormData({ ...formData, tema: e.target.value })} required />
                </div>

                <div className="space-y-2">
                    <label className="lam-label" htmlFor="session-curso-y-grupo">Curso y Grupo</label>
                    <select id="session-curso-y-grupo" className="lam-input"
                        value={formData.curso} onChange={e => setFormData({ ...formData, curso: e.target.value })} required>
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
                    <label className="lam-label" htmlFor="session-enfoque-metodologico-opcional">Enfoque Metodológico</label>
                    <textarea id="session-enfoque-metodologico-opcional" className="lam-input h-32 resize-none"
                        placeholder="Ej. Aprendizaje Cooperativo, Gamificación, Flipped Classroom..."
                        value={formData.descripcion} onChange={e => setFormData({ ...formData, descripcion: e.target.value })} required />
                </div>

                <button type="submit" disabled={loading} className="lam-btn lam-btn-block">
                    {loading && <span className="font-mono" aria-hidden="true">···</span>} Generar Sesión
                </button>
            </form>
        </GeneratorLayout>
    );
}
