# Oliv4strator

Orquestador modular de evaluaciones de seguridad **autorizadas** con Codex CLI o Claude Code. Mantiene alcance, casos, evidencias y sesiones separadas; puede consultar CVEs/advisories públicos de solo lectura y reutilizar resultados compactos. Las aprobaciones del cliente siguen vigentes.

## Instalación

```bash
git clone https://github.com/oliv4s/Oliv4strator.git
cd Oliv4strator
python3 scripts/bootstrap.py
```

Configura tu cliente y su modelo/API antes de arrancar. Tras actualizar, ejecuta `python3 scripts/configure_codex.py` para añadir la herencia de identificadores de sesión al MCP local (sin copiar secretos). Comprueba el MCP con `/mcp`.

## Ejecutar

```bash
# Nueva evaluación. Revisa antes las notas/instrucciones del laboratorio.
python3 scripts/oliva_run.py --case CASE_ID --client codex --profile deepseek --setup-reviewed

# Engagement con varias IPs o servicios relacionados.
python3 scripts/oliva_run.py --case osai-module-3.1 --client codex --interface-preference cli

# Diagnóstico local sin objetivo: identificador especial para una sesión de código.
python3 scripts/oliva_run.py --case code-0000000000000053 --client codex --profile deepseek
```

`CASE_ID` puede ser una IP válida, un identificador heredado o un nombre en minúsculas con letras, números, puntos, guiones y guiones bajos. En un caso con nombre, el lanzador crea el engagement y la sesión **sin autorizar ni seleccionar un destino de red**. Indica los destinos y condiciones autorizados en el prompt; dentro de la sesión, fija el destino activo con `lab_scope` antes de usar herramientas contra él. Cada destino queda bajo `cases/<case_id>/targets/`, mientras el scope y los objetivos de la sesión quedan bajo `sessions/`. Usa `--setup-reviewed` solo tras leer las notas del laboratorio y los prerrequisitos proporcionados. Para Claude usa `--client claude`, sin `--profile`.

**Opciones adicionales del cliente:** ponlas después de `--`; el lanzador valida una lista corta antes de arrancar (nunca las ejecuta mediante una shell):

```bash
# Codex: modelo, búsqueda pública y opciones de visualización.
python3 scripts/oliva_run.py --case CASE_ID --client codex --profile deepseek -- --model deepseek-flash --no-alt-screen

# Claude: modelo, esfuerzo y salida detallada.
python3 scripts/oliva_run.py --case CASE_ID --client claude -- --model sonnet --effort high --verbose
```

Opciones compatibles: Codex (`--model`/`-m`, `--search`, `--no-alt-screen`, `--no-daemon`, `--yolo`, `--strict-config`, `--sandbox read-only|workspace-write`, `--ask-for-approval on-request`) y Claude (`--model`, `--effort low|medium|high`, `--verbose`, `--no-session-persistence`, `--permission-mode default|plan`). El lanzador reenvía `--yolo` solo cuando lo indicas expresamente; Codex determina su efecto sobre las aprobaciones y el aislamiento. Las demás opciones no incluidas en la lista se rechazan. El cliente podría cambiar las opciones soportadas entre versiones.

**Prioridad CLI:** cuando una tarea se pueda realizar de forma equivalente y autorizada en terminal, prefiérela a GUI/RDP. Si la interfaz gráfica es imprescindible, úsala; evita repetir una acción que no produce evidencia nueva. Para salidas largas, guarda el texto localmente y consulta solo fragmentos.

## Consultas y eficiencia

- `oliva_research`: NVD, GitHub Advisories y metadatos de repositorios públicos (solo lectura, caché; no amplía el scope ni ejecuta código de terceros).
- `oliva_output`: lee resúmenes o rangos de archivos de texto del workspace (no intercepta comandos nativos de Codex).
- `oliva_guard`: preflight, progreso con IDs de evidencia reales y alertas de esperas o repeticiones **MCP**. Si el MCP no recibe las variables del lanzador, suministra `case_id` y `session_id` explícitos.
- `oliva_diagnostics`: motivos agregados de denegación del hook; no ve los diálogos de aprobación nativos de Codex.
- Umbrales iniciales: **90 s** de espera informada, **15 min** sin evidencia nueva verificada (tiempo de reloj), **3** respuestas MCP idénticas consecutivas; **0,75 USD** de aviso y **1,00 USD** para revisión si introduces el coste real.

```bash
# Guardar stdout de una herramienta de línea de comandos NO interactiva:
# COMANDO_AUTORIZADO | python3 scripts/oliva_capture.py --case CASE_ID --session SESSION_ID

# Consultar el estado/coste comunicado (nunca obtiene facturas de DeepSeek):
python3 scripts/oliva_guard.py --case CASE_ID --session SESSION_ID status
python3 scripts/oliva_guard.py --case CASE_ID --session SESSION_ID spend --usd 0.75

# Analizar un export de sesiones, sin mezclar sesiones que comparten IP:
python3 scripts/oliva_review_export.py export-test6.zip
```

El lanzador ofrece avisos locales, pero **no puede cancelar comandos `exec_command`/`write_stdin` internos** ni garantizar un límite de facturación. Los umbrales solicitan revisión y checkpoint; no sustituyen los permisos ni demuestran que un intento sea inútil.

## Sesiones, evidencias y limpieza

```bash
python3 scripts/oliva_sessions.py list
python3 scripts/oliva_sessions.py list --case CASE_ID
python3 scripts/oliva_sessions.py prune          # vista previa
python3 scripts/oliva_sessions.py prune --apply  # solo cuarentenas caducadas >=7 días
```

Cuando una tarea termina y no quedan procesos relevantes, el agente usa `oliva_artifact(action="finalize")`: conserva las evidencias registradas, elimina únicamente descartables **identificados y sin cambios** y coloca los demás archivos en cuarentena recuperable. En una interrupción **no se borra nada automáticamente**. El cierre deja un informe por **caso y sesión** en `cases/<case_id>/session-reports/<session_id>.json`.

Para restaurar una sesión: `python3 scripts/oliva_workspace.py restore --case CASE_ID --session SESSION_ID`.

Más información: [arquitectura](docs/ARCHITECTURE.md), [mantenimiento](docs/MAINTENANCE.md) y [eficiencia](harness/efficiency/README.md). Los datos reales de `programs/`, `cases/` y `work/` no deben versionarse; los ejemplos son ficticios.

## OSAI / AI-300

La especialización educativa OSAI usa el mismo core, con perfil, skills y evaluación offline por sección. Empieza por [OSAI](osai/README.md). El reconocimiento de AI del módulo 2 puede analizar capturas locales con `python3 scripts/oliva_osai_recon.py --input LOCAL_DIR`; no ejecuta escaneos ni acceso de red. Las observaciones HTTP grabadas pueden auditarse con `scripts/oliva_osai_review.py` (sin red, con salida compacta). Para 2.3.3 y 2.4.1 hay revisores offline de metadatos RAG y telemetría SIEM (`oliva_osai_rag_review.py` y `oliva_osai_siem_review.py`); el análisis SIEM es defensivo y no implementa evasión de detección. Los PDFs, soluciones y resultados privados **no se suben a Git**.


### OSAI session behavior
OSAI sessions use launcher-bound scope and a per-session objective ledger (`oliva_goals`). Routine technical choices should not interrupt the operator; changes to scope or authorization still require explicit review. See `docs/ARCHITECTURE.md`.

### OSAI Module 2.3.2
Model fingerprinting evidence review: `python3 scripts/oliva_osai_fingerprint_review.py --input LOCAL_JSON`. Offline only; see `osai/evaluations/module-02/fingerprinting/README.md`.
