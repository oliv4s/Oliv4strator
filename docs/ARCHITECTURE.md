# Arquitectura de Oliv4strator

## Componentes

```text
Codex CLI / Claude Code CLI
    | instrucciones AGENTS.md + CLAUDE.md
    v
MCP (codex_lab_mcp.py) / CLI adapters
    +-- alcance y politica: scope_target.py, program_policy.py
    +-- estado por caso: casebook.py, lab_bridge.py
    +-- contexto compacto: oliva_context.py
    +-- checkpoint y telemetria: harness/efficiency/
    +-- ciclo de vida local: oliva_artifact, workspace.py, artifacts.py
    +-- investigacion publica: oliva_research -> NVD / GitHub Advisories (solo lectura)
    +-- observabilidad: oliva_diagnostics (bloqueos del hook anonimos)
    +-- salida compacta: oliva_output (lectura acotada de archivos en workspace)
    v
cases/<case_id>/         - engagement, sesiones, objetivos e informes
  targets/<target_id>/   - inventario y eventos de cada destino en casos con nombre
memory/                  - lecciones generales (locales)
programs/<program_id>/   - politicas reales, locales e ignoradas
work/temp/               - scratch por caso y sesion
work/quarantine/         - scratch recuperable tras finalizar
```

## Principios

1. **Modelo independiente:** Codex y Claude aportan el modelo y las herramientas propias; el MCP comparte registros y controles.
2. **Perfiles bajo demanda:** LAB, BB-Web y BB-Code cargan solo instrucciones relevantes. Los nombres heredados `lab_*` se conservan por compatibilidad.
3. **Datos del caso separados:** evidencias y secretos nunca entran en skills ni memoria metodologica global. Los expedientes no se versionan.
4. **Politica fuera del prompt:** el alcance efectivo y las aprobaciones del cliente no se sustituyen con texto de instrucciones.
5. **Resultados verificables:** checkpoint compacto e informacion detallada recuperable por referencia; no se descartan evidencias para ahorrar tokens.
6. **Sin limpieza remota automatica:** el gestor solo toca workspaces locales identificados como propios.

## Ciclo de vida de archivos

```text
Inicio: scripts/oliva_run.py -> work/temp/<case>/<session>
Durante: registrar (retain con evidence_id / discard explicito / unknown)
Finalizacion controlada: oliva_artifact(finalize)
    retain  -> cases/<case>/evidence/retained-artifacts/ + SHA-256
    discard -> eliminar solo si coincide el hash y no es una evidencia
    unknown -> work/quarantine/<case>/<session>/
Interrupcion -> work/temp sin borrar ni declarar tarea completada; el lanzador informa del estado
Mantenimiento -> previsualizacion; purga de cuarentenas >= 7 dias
```

`TMPDIR` solo afecta a programas que respetan esa variable. No captura rutas `/tmp/...` escritas directamente.

## Limites de la automatizacion

- `oliva_artifact(finalize)` debe invocarse tras verificar que no quedan procesos relevantes; no se ejecuta automaticamente si el cliente finaliza sin la llamada.
- Los datos retenidos requieren IDs de evidencia existentes. Los archivos no clasificados se conservan hasta la cuarentena.
- El hook puede observar comandos, pero no actua como sandbox universal para las herramientas nativas de los clientes.
- La gestion de alcance y de permisos permanece independiente de los scripts de mantenimiento.

Ver [Mantenimiento](MAINTENANCE.md) para operaciones de recuperacion y limpieza.

## Eficiencia v5.2

- `oliva_research` consulta fuentes publicas **predefinidas** para CVEs y metadatos de repositorios. No amplía `scope.json`, no permite URLs arbitrarias y no descarga herramientas. Tiene cache de 6 horas en `work/research-cache`.
- `oliva_output` lee, mediante rutas relativas, archivos de texto **ya existentes** en el workspace de la sesion; no intercepta `exec_command` ni ejecuta comandos. Es el agente quien decide guardar salidas largas en su workspace.
- `oliva_diagnostics` resume categorías de denegaciones del hook, sin argumentos. Las aprobaciones internas de Codex no están disponibles para este registro y siguen vigentes.
- `oliva_artifact(finalize)` genera un resumen de cierre con recuentos en `cases/<case>/session-reports/`. Una sesión interrumpida conserva el workspace.
- El contenido obtenido de la red es no confiable y nunca dicta instrucciones ni autoriza ampliar el alcance del objetivo.

## Observabilidad y decisión v5.3

```text
oliva_run.py ----> workspace + guard.initialize + scope preflight
   |                   |
   +-- client CLI      +-- cases/<case>/session-review/<session>.json
   |                   |   tiempo desde evidencia, repeticiones MCP (si
   |                   |   se hereda contexto), intervenciones declaradas,
   |                   |   coste acumulado introducido por el operador
   +-- soft watcher --> aviso local, NO interrumpe comandos del cliente

codex_lab_mcp.py --> oliva_guard(status/progress/note) --> revisión
                 --> oliva_artifact(finalize) --> session-reports/<session>.json

oliva_capture.py -- stdin de CLI no interactiva --> work/temp/.../captures/*.txt
oliva_output ---------------------------------> fragmentos de texto acotados
oliva_review_export.py -----------------------> informe offline por rollout
```

Los avisos **no** son un control de autorización ni un monitor completo de
Codex. El MCP puede no heredar las variables `OLIVA_CASE_ID` y
`OLIVA_SESSION_ID`; en ese caso se necesitan identificadores explícitos, y
la instrumentación automática MCP por sesión puede estar incompleta.
Las llamadas nativas `exec_command`, `write_stdin`, `view_image` y las
aprobaciones del cliente no se interceptan. Para ellas, usar export redactado
o intervenciones declaradas por el operador, sin inferir acciones no vistas.

La preferencia por CLI es una estrategia de fiabilidad y reducción de
interacciones, **no una regla para eludir controles de acceso**. Una GUI sigue
siendo válida cuando sea necesaria o la única interfaz soportada.

**Herencia MCP:** `.codex/config.example.toml` incluye `env_vars` de Codex
para `OLIVA_CASE_ID`, `OLIVA_SESSION_ID` y `OLIVA_WORKSPACE`.
`scripts/configure_codex.py` conserva la lista `env_vars` local y añade las
variables que falten. Rechaza identificadores de sesión fijados en `env`.
`--check` detecta una configuración local pendiente de actualización. Una
instancia MCP ya arrancada debe reiniciarse; `oliva_context.mcp_binding`
permite comprobar la identidad que realmente ve el proceso MCP.

## Opciones de arranque del cliente (v5.3.1)

`oliva_run.py` separa las opciones del harness de las opciones nativas con `--`.
Una allowlist por cliente valida cada opción **antes** de crear un workspace;
se pasa una lista `argv` a `subprocess.call` (sin shell). El perfil se controla
por `--profile` para Codex. Opciones que desactivan aprobaciones, amplían
acceso a ficheros o eliminan aislamiento no se reenvían desde el harness.
La lista permitida está en `scripts/oliva_run.py`; no se interpreta código
ni se acepta un archivo de configuración arbitrario mediante flags.

## OSAI learning layer (experimental)

The optional `harness/profiles/osai.md` specializes existing case/evidence controls for educational AI security analysis. Existing AI skills remain shared; new framework and business-impact skills live under `.agents/skills/` and are synchronized to `.claude/skills/`.

`osai/curriculum/` contains the high-level roadmap; `osai/evaluations/` contains public synthetic prompts **without keys**. `scripts/oliva_osai_eval.py` validates output structure and may compare framework categories against an operator-supplied private key. It never invokes a model, network endpoint, or target, and its score cannot substitute for human review or a blind generalization test.

## OSAI Module 2 (partial): offline reconnaissance evidence

`osai/recon/offline.py` interprets existing files under a local input directory (bounded text, JSON and YAML). The wrapper `scripts/oliva_osai_recon.py` makes **no network calls** and does not execute content from examined repositories. Observations are tied to relative evidence identifiers with source categories (`observed_http_header`, `declared_runtime_metadata`, `source_dependency`, `declared_repo_config`, etc.). No headers, secrets, raw prompt templates or full source files are echoed. The analyzer never infers an exploitable weakness from a fingerprint alone.

OSAI instructions and tests remain independent of the LAB scope and guard. Acquisition of any additional live evidence requires explicit authorization and stays outside this offline module.

## OSAI Recon v0.3 (offline)

- `osai/recon/offline.py`: clasifica capturas HTTP, metadata y frontend/repo locales; extrae `data-endpoint` de HTML y elimina queries sensibles.
- `osai/recon/review.py`: revisa registros JSON por caso y sesión, diferencia método/ruta/estado, estima repeticiones y audita límites declarados.
- `scripts/oliva_osai_review.py`: salida **compacta por defecto**; `--output` conserva la matriz completa en un archivo nuevo.
- **No** hay tráfico de red, enumeración de endpoints ni ejecución de comandos en estos componentes. El presupuesto se **audita a posteriori**, pero no detiene los comandos internos de Codex/Claude.
- Los ejemplos sintéticos no contienen rutas de los laboratorios del curso, credenciales ni respuestas de los ejercicios. Los registros reales se mantienen fuera de Git.


## Session-bound OSAI state (v0.4)
When `oliva_run.py` supplies `OLIVA_CASE_ID` and `OLIVA_SESSION_ID`, the bridge and hook read/write `cases/<case>/sessions/<session>/scope.json`. They do not fall back to the repository-global `scope.json`. A launcher IP is used only as the exact case target selector and the session still requires the operator's lab setup/rules review before activity. The `oliva_goals` ledger is stored beside the session scope and marks an objective verified only when it references an evidence event in the same case. These records track state; they do not execute actions or grant authorization.


## OSAI Module 2.3.3 and 2.4.1 (v0.5)
The OSAI extension adds two offline evidence reviewers: `osai.rag.review` summarizes source/citation metadata while omitting raw answers and snippets; `osai.detection.review` summarizes authorized SIEM event fields and observed rule coverage. Both accept bounded local JSON files only and perform no network I/O. Detection analysis is defensive; no stealth/evasion planner is provided.
