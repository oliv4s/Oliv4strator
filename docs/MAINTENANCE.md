# Mantenimiento de sesiones y artefactos (solo equipo local)

Este procedimiento no borra archivos del objetivo ni de `/tmp` global. Se limita a las carpetas administradas por Oliv4strator.

## 1. Ver el estado sin borrar nada

```bash
python3 scripts/oliva_sessions.py list
python3 scripts/oliva_sessions.py list --case CASE_ID
python3 scripts/oliva_workspace.py status --case CASE_ID --session SESSION_ID
```

El inventario muestra cantidad de archivos, bytes y estado; no abre ni imprime el contenido de las evidencias. Los workspaces no administrados o con marcadores invalidos se omiten.

## 2. Al terminar normalmente

El cliente llama a `oliva_artifact(action="finalize", outcome="completed")` cuando la tarea esta verificada y han terminado los procesos locales. Los resultados registrados con IDs de evidencia se conservan en `cases/`. Los temporales marcados `discard` se eliminan solo si no han cambiado. Lo restante va a cuarentena recuperable.

**Importante:** el lanzador `oliva_run.py` no asume que una salida con codigo 0 implique que la tarea este terminada. Si se interrumpe la sesion, los archivos se conservan.

## 3. Recuperar una sesion finalizada

```bash
python3 scripts/oliva_workspace.py restore --case CASE_ID --session SESSION_ID
```

Esto restaura el workspace de cuarentena a `work/temp/`, sin reabrir automaticamente la investigacion ni el alcance.

## 4. Quarantine: revisar y purgar

```bash
# Inventario
python3 scripts/oliva_sessions.py list

# Vista previa, sin borrado
python3 scripts/oliva_sessions.py prune

# Elimina solo cuarentenas finalizadas y elegibles tras 7 dias
python3 scripts/oliva_sessions.py prune --apply
```

La purga comprueba marcador de propiedad, antiguedad, actividad reciente, directorios y enlaces; en caso de duda omite el elemento. Una finalizacion MCP tambien puede purgar cuarentenas antiguas como mantenimiento ocasional. **No existe un daemon en segundo plano ni limpieza automatica basada en la hora.**

## 5. Sesion activa abandonada

```bash
# Inspecciona primero
python3 scripts/oliva_workspace.py inspect --case CASE_ID --session SESSION_ID

# Vista previa de borrado manual de un workspace activo (>24h por defecto)
python3 scripts/oliva_workspace.py clean --case CASE_ID --session SESSION_ID
```

`clean --apply` existe para casos excepcionales; no lo ejecutes mientras haya procesos en curso ni si faltan evidencias por conservar. Es irreversible para ese workspace. Prioriza reanudar la sesion, clasificar archivos y finalizar de forma controlada. La opcion `--min-age-hours` reduce el umbral de antiguedad y debe manejarse con cuidado.

## 6. Datos publicados accidentalmente

Los perfiles reales bajo `programs/` estan ignorados, pero Git puede seguir archivos agregados antes de configurar `.gitignore`. Revisa `git ls-files programs/`, y retira los perfiles particulares del indice sin incluirlos en futuros commits. Esto **no reescribe** el historial ya publicado; si hubo secretos, revocalos y planifica una limpieza del historial por separado.

## Informe de cierre v5.2

Cuando `oliva_artifact(action="finalize")` termina, se guarda un resumen de recuentos en
`cases/<case_id>/session-reports/<session_id>.json` (carpeta ignorada por Git).
Incluye `retained`, `discarded`, `quarantined`, resultado y fecha. No guarda
argumentos de comandos ni salidas completas. Si una interrupcion ocurre antes
del cierre, el workspace permanece activo.

`oliva_diagnostics` resume los bloqueos causados por el hook local. **No**
registra ni evita los permisos obligatorios del cliente Codex o Claude.

## Consulta documental y salidas largas

- `oliva_research`: NVD y advisories oficiales con cache local de 6 h y limites de peticiones.
- `oliva_output`: lectura por fragmentos de logs de texto bajo el workspace de la sesion.
- No usar `lab_scope` para incorporar fuentes publicas; el alcance se reserva para el objetivo.
- Descargar o ejecutar herramientas de terceros continua separado y requiere revision.

## Sesiones y revisiones v5.3

Si haces varios lanzamientos con la **misma IP**, cada uno lleva un `session_id`
diferente. `case_inventory.json` puede mostrar el mismo contenido de caso en ambos
exports; para comparar tiempos y bloqueos usa `codex_metrics.json` +
`tool_timeline.json` de **cada sesión**:

```bash
python3 scripts/oliva_review_export.py export-test6.zip
```

El informe identifica esperas de herramientas superiores a 90 s, repeticiones de
argumentos del export, salida abundante, compactaciones y llamadas sin respuesta.
No incluye el diálogo de Codex ni permite inferir si una espera fue una aprobación.

El lanzador guarda un registro mínimo en
`cases/<case_id>/session-review/<session_id>.json` (ignorado por Git).
Puedes consultar el estado desde otro terminal mientras la sesión corre:

```bash
python3 scripts/oliva_guard.py --case CASE_ID --session SESSION_ID status
# Copiar el coste ACUMULADO real mostrado por el proveedor, nunca una estimación:
python3 scripts/oliva_guard.py --case CASE_ID --session SESSION_ID spend --usd 1.00
# Registro opcional de intervención del operador, sin guardar la pista ni secretos:
python3 scripts/oliva_guard.py --case CASE_ID --session SESSION_ID note --kind human_hint
```

Los avisos de v5.3 son **orientativos**: 90 s para una espera informada,
15 min desde la última evidencia verificada, tres resultados idénticos MCP,
0,75 USD de alerta / 1 USD para revisar cuando haya coste aportado por el
operador. No son un interruptor en la API del proveedor. El monitor del
lanzador no puede observar `exec_command`, `view_image` ni las aprobaciones
nativas; tampoco conoce si una pausa fue intencionada.

`oliva_capture.py` solo almacena bytes recibidos por stdin (límite 12 MiB) en
`work/temp/<case>/<session>/captures/`. No inicia ni modifica herramientas ni
procesos. El archivo completo se mantiene privado y sigue las reglas normales
de cuarentena y retención; la salida mostrada al modelo es breve. Evita usar
captura por pipe con herramientas que exigen terminal interactivo.

Para que Codex traspase los identificadores al MCP, ejecuta
`python3 scripts/configure_codex.py` tras actualizar y reinicia Codex.
El configurador conserva los nombres existentes en `env_vars` y añade
`OLIVA_CASE_ID`, `OLIVA_SESSION_ID` y `OLIVA_WORKSPACE` si faltan. Rechaza
identificadores `OLIVA_*` fijados en `env`, porque pueden apuntar a una sesión
anterior. Usa `python3 scripts/configure_codex.py --check` para validar la
configuración local; reinicia Codex después de corregirla. Nunca añadas
secretos a esa lista para este fin.
