@AGENTS.md

## Claude Code

Usa el MCP `oliva_lab` del proyecto y las skills de `.claude/skills/`. Consulta `lab_status.profile` y sigue `LAB`, `BB-Web` o `BB-Code` según el prompt del usuario. El hook registra eventos de Bash; en los perfiles bug bounty no intenta restringir scripts o navegador, por lo que debes respetar el alcance y las reglas del programa al usar herramientas nativas.


Para el itinerario OSAI, usa `harness/profiles/osai.md` y activa únicamente las skills correspondientes al ejercicio. No publiques PDFs, soluciones ni datos privados del curso.


## OSAI goal-driven operation
- Parse exercise questions into `oliva_goals` entries and update them only with evidence from the same case/session.
- Make routine tool and workflow choices autonomously within the recorded scope. Do not ask preference questions when the goal is clear.
- Never inherit a repository-global or prior-session scope. Stop on identity mismatch or missing authorization; do not silently widen scope or budgets.
- Prefer equivalent CLI observations; preserve uncertainty and distinguish HTTP authentication responses from backend functionality.


Para OSAI módulo 2, usa `osai-rag-assessment` para revisar metadatos de recuperación RAG y `osai-siem-observability` para revisar logs y cobertura defensiva. No generes técnicas para evitar alertas ni ocultar actividad. Si el enunciado dice cuatro preguntas pero contiene tres objetivos explícitos, registra esos tres y continúa; no inventes una cuarta pregunta.
