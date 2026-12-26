#!/usr/bin/env python3
"""Local stdio MCP adapter for the existing Oliv4strator Python core.

Run this on the Kali WSL2 Codex host. Codex and Claude retain their native
tools; this server supplies durable scope, evidence and reporting helpers.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from typing import Any

import lab_bridge
import oliva_context
import oliva_mcp_catalog
from pathlib import Path
from harness.efficiency import checkpoint as oliva_checkpoint_v2
from harness.efficiency import visual as oliva_visual_v2
from harness.efficiency import watch as oliva_watch_v2
from harness.efficiency import mcp_lifecycle as oliva_mcp_lifecycle
from harness.efficiency import artifacts as oliva_artifacts_v5
from harness.efficiency import research as oliva_research_v52
from harness.efficiency import output_manager as oliva_output_v52
from harness.efficiency import approvals as oliva_approvals_v52
from harness.efficiency import guard as oliva_guard_v53
from harness.efficiency import goals as oliva_goals_v04
from harness.efficiency import evidence_window
from harness.efficiency import case_evidence as oliva_case_evidence_v064


def schema(properties: dict[str, dict] | None = None, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties or {},
            "required": required or [], "additionalProperties": False}


S = {"type": "string"}
I = {"type": "integer"}
B = {"type": "boolean"}
HEADERS = {"type": "object", "additionalProperties": S}
STRINGS = {"type": "array", "items": S}
UPLOAD = schema({"file": S, "field": S, "content_type": S, "fields": HEADERS}, ["file"])


def tool(name: str, description: str, properties: dict | None = None,
         required: list[str] | None = None, read_only: bool = False,
         open_world: bool = False) -> dict:
    return {"name": name, "description": description,
            "inputSchema": schema(properties, required),
            "annotations": {"readOnlyHint": read_only, "openWorldHint": open_world}}


TOOLS = [
    # OLIVA_OPTIMIZER_V1
    # OLIVA_EFFICIENCY_V2
    tool("oliva_artifact", "Keep evidence-linked local artifacts, finalize at task end, or restore the same launcher-bound session after user continuation. No target cleanup.",
         {"action": {"type": "string", "enum": ["init", "status", "register", "finalize", "restore"]},
          "case_id": S, "session_id": S,
          "file": S, "disposition": {"type": "string", "enum": ["retain", "discard"]},
          "evidence_ids": STRINGS, "note": S,
          "outcome": {"type": "string", "enum": ["completed", "partial", "stopped"]}},
         ["action"]),
    tool("oliva_research", "Read-only public NVD CVE lookup, GitHub advisories or public repository metadata. Cached. No arbitrary URL, exploit download or target traffic.",
         {"source": {"type": "string", "enum": ["nvd", "github_advisory", "github_repo"]},
          "cve_id": S, "keyword": S, "repository": S}, ["source"], read_only=True, open_world=True),
    tool("oliva_output", "Read bounded preview/lines of a text output already saved in the managed case workspace.",
         {"file": S, "case_id": S, "session_id": S,
          "mode": {"type": "string", "enum": ["summary", "lines"]},
          "start_line": I, "max_lines": I}, ["file"], read_only=True),
    tool("oliva_diagnostics", "Aggregate anonymized hook denial categories. Native Codex permission prompts are not observable here.",
         read_only=True),
    tool("oliva_goals", "Track objectives. Analysis questions may be answered with a reasoned answer and explicit uncertainty. Practical goals require case evidence for verified. Evidence IDs link records; review answer correctness separately.",
         {"action": {"type": "string", "enum": ["list", "add", "update"]},
          "case_id": S, "session_id": S, "goal_id": S, "description": S,
          "goal_type": {"type": "string", "enum": ["analysis", "practical"]}, "answer": S,
          "expected_evidence": S, "status": {"type": "string", "enum": ["pending", "in_progress", "partial", "answered", "verified", "blocked"]},
          "evidence_id": S, "note": S}, ["action"]),
    tool("oliva_case_evidence", "Record an offline source review in the active named case, without assigning it to a lab IP or contacting a target. This records provenance, not answer correctness.",
         {"source_type": {"type": "string", "enum": ["public_reference", "provided_material", "local_artifact", "operator_report"]},
          "reference": S, "observation": S, "limitation": S},
         ["source_type", "reference", "observation"]),
    tool("oliva_guard", "Session preflight and progress review. Evidence IDs are verified; budget is operator-entered via CLI, not token billing. No target traffic.",
         {"action": {"type": "string", "enum": ["status", "progress", "note"]},
          "case_id": S, "session_id": S, "evidence_id": S,
          "kind": {"type": "string", "enum": ["wait", "repeated_result"]}, "seconds": I},
         ["action"]),
    tool("oliva_checkpoint", "Read or save compact case checkpoint references; not authorization.",
         {"action": {"type": "string", "enum": ["load", "save"]},
          "case_id": {"type": "string"}, "payload": {"type": "object"},
          "expected_revision": I, "mode": {"type": "string", "enum": ["summary", "details"]},
          "max_items": I}),
    tool("oliva_progress", "Summarize passive MCP repetition warnings without replaying tools.",
         {"repeat_threshold": I}, read_only=True),
    tool("oliva_visual", "Exact image digest lookup; does not intercept view_image.",
         {"case_id": {"type": "string"}, "image_path": {"type": "string"},
          "record": {"type": "boolean"}, "note": {"type": "string"}}),
    tool("oliva_context", "Snapshot compacto del caso con presupuesto estimado de tokens; no ejecuta acciones.",
         {"max_tokens": I}, read_only=True),
    tool("lab_status", "Estado del destino, servicios, intentos y foco. Empieza aquí.", read_only=True),
    tool("lab_case", "Expediente del destino activo con hipótesis y eventos recientes.", read_only=True),
    tool("lab_attempts", "Historial compacto de pruebas del destino activo. Consulta antes de repetir una sonda o tras compactar contexto.",
         {"filter_operation": {"type": "string", "enum": sorted(lab_bridge.ACTION_OPERATIONS | {"shell"})},
          "port": I, "limit": I}, read_only=True),
    tool("lab_preflight", "Comprueba sin tráfico de red la ruta local a la IP y si un puerto de callback está escuchando fuera de loopback.",
         {"listener_port": I, "callback_host": S}, read_only=True),
    tool("lab_review", "Métricas de atasco y revisión de una sesión.", read_only=True),
    tool("lab_focus", "Organiza opcionalmente una línea de investigación y consulta su progreso. El presupuesto es orientativo y no bloquea pruebas.",
         {"action": {"type": "string", "enum": ["status", "start", "pivot", "extend", "close"]},
          "avenue": {"type": "string", "enum": ["recon", "authentication", "authorization", "input_validation", "file_handling", "business_logic", "cryptography", "initial_access", "post_access", "privilege_escalation", "other"]},
          "branch_key": S, "question": S, "basis": S, "test": S,
          "expected": S, "prior_result": S, "evidence_id": S, "new_observation": S}, ["action"]),
    tool("lab_hypothesis", "Propón o valora una hipótesis usando IDs reales de evidencia.",
         {"action": {"type": "string", "enum": ["propose", "assess"]},
          "hypothesis_id": S, "claim": S, "expected": S, "next_test": S,
          "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
          "status": {"type": "string", "enum": ["open", "supported", "rejected", "confirmed"]},
          "evidence_ids": STRINGS, "note": S}, ["action"]),
    tool("lab_memory", "Consulta métodos de pentesting reutilizables por tecnología o fase.",
         {"technology": S, "phase": {"type": "string", "enum": ["recon", "enumeration", "validation", "code_review", "initial_access", "post_access", "privilege_escalation"]}}, read_only=True),
    tool("lab_text", "Lee o busca texto por páginas en archivos del proyecto y artifact:<id>.",
         {"source": S, "mode": {"type": "string", "enum": ["lines", "search"]},
          "start": I, "count": I, "query": S}, ["source"], read_only=True),
    tool("lab_evidence", "Registra una observación ya obtenida con shell, navegador o prueba local, junto con su control, para citarla en hipótesis e informes. No ejecuta pruebas.",
         {"source": {"type": "string", "enum": ["browser", "shell", "local_test", "manual", "mcp"]},
          "observation": S, "control": S}, ["source", "observation"]),
    tool("lab_method", "Guarda o contrasta una decisión metodológica reutilizable con evidencia real.",
         {"action": {"type": "string", "enum": ["add", "observe"]}, "method_id": S,
          "phase": {"type": "string", "enum": ["recon", "enumeration", "validation", "code_review", "initial_access", "post_access", "privilege_escalation"]},
          "technology": S, "signal": S, "question": S, "test": S, "supports": S,
          "refutes": S, "next_if_supported": S, "next_if_refuted": S, "pitfall": S,
          "evidence_id": S, "result": {"type": "string", "enum": ["supported", "refuted", "inconclusive"]}},
         ["action", "evidence_id", "result"]),
    tool("lab_scope", "Perfil LAB: fija o cambia la IP o URL exacta indicada por el usuario. Opcionalmente registra alias de hostname del objetivo y una allowlist externa de descargas de solo lectura (GitHub u otros).",
         {"ip": S, "url": S, "authorization_note": S,
          "allowed_hosts": STRINGS, "external_allowlist": STRINGS}),
    tool("lab_program_status", "Muestra programas disponibles, política activa, tráfico realizado y límites locales opcionales.",
         read_only=True),
    tool("lab_code_status", "BB-Code: comprueba revisión Git y si el remoto origin del checkout coincide con el repositorio autorizado; no envía tráfico.",
         read_only=True),
    tool("lab_program_check", "Comprueba una URL web o repositorio contra la política del programa sin enviar tráfico.",
         {"program_id": S, "url": S, "repository_url": S, "surface": S,
          "basis": S}, read_only=True),
    tool("lab_program_activate", "Activa BB-Web o BB-Code según la política. Para BB-Code indica checkout_path; el prompt del usuario define el programa autorizado. Omite límites locales salvo petición expresa.",
         {"program_id": S, "profile": {"type": "string", "enum": ["BB-Web", "BB-Code"]},
          "repository_url": S, "checkout_path": S, "authorization_note": S,
          "hourly_limit": I, "min_interval_seconds": I},
         ["program_id"]),
    tool("lab_program_http", "Una petición HTTPS dentro del programa activo; aplica los identificadores HTTP requeridos, límites locales configurados y no sigue redirecciones. Compara controles y variantes con efecto observable.",
         {"url": S, "method": S, "surface": S,
          "basis": S, "interaction": {"type": "string", "enum": ["non_mutating", "own_test_account"]},
          "headers": HEADERS, "cookie": S, "session": S, "body": S, "retry_reason": S},
         ["url", "method"]),
    tool("lab_program_discover", "Hace un solo GET autorizado y extrae rutas de HTML, robots.txt, sitemaps o JS; no visita los enlaces encontrados. Usa las rutas observadas para ampliar hipótesis con criterio.",
         {"url": S, "surface": S, "basis": S, "headers": HEADERS,
          "cookie": S, "session": S, "retry_reason": S}, ["url"]),
    tool("lab_program_paths", "Comprueba hasta 30 rutas elegidas en un origen autorizado con GET/HEAD. Cada petición pasa por la política y se detiene ante 429/503.",
         {"base_url": S, "paths": STRINGS,
          "method": {"type": "string", "enum": ["GET", "HEAD"]},
          "reason": S, "surface": S, "basis": S, "headers": HEADERS,
          "cookie": S, "session": S, "start_index": I, "retry_reason": S},
         ["base_url", "paths", "reason"]),
    tool("lab_program_finding", "Documenta una candidata concreta ya verificada con uno o dos intentos decisivos y pasos completos; permite seguir investigando otras vías. Genera un borrador local para revisión manual.",
         {"title": S, "category": S, "affected_url": S, "surface": S, "basis": S,
          "proof": S, "impact_hypothesis": S, "technical_reproduction": S,
          "reproduction_steps": STRINGS,
          "confirming_attempt_ids": STRINGS},
         ["title", "category", "affected_url", "proof", "impact_hypothesis",
          "technical_reproduction", "reproduction_steps", "confirming_attempt_ids"]),
    tool("lab_program_findings", "Lista o lee borradores locales de PoC del programa activo.",
         {"finding_id": S}, read_only=True),
    tool("lab_code_finding", "BB-Code: guarda una PoC local reproducible con versión, ruta de código, condiciones, efecto observado y evidencia del expediente; genera borrador Markdown.",
         {"title": S, "category": S, "repository_url": S, "affected_version": S,
          "source_location": S, "conditions": S, "proof": S,
          "impact_hypothesis": S, "technical_reproduction": S,
          "reproduction_steps": STRINGS, "confirming_evidence_ids": STRINGS,
          "related_advisories": S},
         ["title", "category", "affected_version", "source_location", "conditions",
          "proof", "impact_hypothesis", "technical_reproduction", "reproduction_steps",
           "confirming_evidence_ids", "related_advisories"]),
    tool("lab_scan", "Escanea puertos TCP de la IP aprobada; conserva el inventario previo.",
         {"ports": S, "retry_reason": S}, ["ports"]),
    tool("lab_http", "HTTP contra IP y puerto observados, con Host y sesiones. upload adjunta un archivo del workspace como multipart.",
         {"port": I, "method": S, "path": S, "host": S, "headers": HEADERS,
          "cookie": S, "session": S, "follow_redirects": B, "body": S, "upload": UPLOAD,
          "tls": B, "save": B, "retry_reason": S}, ["port", "method", "path"]),
    tool("lab_web_http", "HTTP contra el origen web exacto aprobado; no sigue redirecciones externas.",
         {"method": S, "path": S, "headers": HEADERS, "cookie": S,
          "session": S, "follow_redirects": B, "body": S, "upload": UPLOAD, "tls_verify": B,
          "save": B, "retry_reason": S}, ["method", "path"]),
    tool("lab_tcp", "Lee un banner o envía un payload corto al puerto observado.",
         {"port": I, "payload": S, "retry_reason": S}, ["port"]),
    tool("lab_pcap", "Analiza un artefacto PCAP guardado y extrae solicitudes FTP.",
         {"artifact_id": S, "retry_reason": S}, ["artifact_id"]),
    tool("lab_ssh", "Ejecuta un comando SSH en IP y puerto observados. Valida acceso primero con command=id.",
         {"port": I, "username": S, "password": S, "command": S, "retry_reason": S},
         ["username", "password", "command"]),
    tool("lab_ssh_probe", "Tras SSH validado, ejecuta una sonda fija de identidad, permisos o flags.",
         {"port": I, "username": S, "password": S,
          "probe": {"type": "string", "enum": ["identity", "system", "groups", "sudo", "capabilities", "suid", "user_flag", "root_flag"]},
          "retry_reason": S}, ["username", "password", "probe"]),
]
BY_NAME = {item["name"]: item for item in TOOLS}


def call(name: str, arguments: object) -> dict:
    canonical = oliva_mcp_catalog.canonical_name(name)
    if name not in {item["name"] for item in oliva_mcp_catalog.visible(TOOLS)}:
        return {"content": [{"type": "text", "text": f"Herramienta desconocida: {name}"}], "isError": True}
    if not isinstance(arguments, dict):
        return {"content": [{"type": "text", "text": "Argumentos JSON inválidos"}], "isError": True}
    allowed = set(BY_NAME[canonical]["inputSchema"]["properties"])
    extra = set(arguments) - allowed
    if extra:
        return {"content": [{"type": "text", "text": f"Campos no admitidos: {', '.join(sorted(extra))}"}], "isError": True}
    operation = canonical.removeprefix("lab_")
    # Never accept an operation value from arguments: callers can only invoke
    # named MCP tools, not arbitrary bridge operations.
    try:
        if canonical == "oliva_artifact":
            repo = Path(__file__).resolve().parent
            case_id = arguments.get("case_id") or os.environ.get("OLIVA_CASE_ID")
            session_id = arguments.get("session_id") or os.environ.get("OLIVA_SESSION_ID")
            if not case_id or not session_id:
                raise ValueError("case_id and session_id required unless using scripts/oliva_run.py")
            action = arguments["action"]
            if action == "init":
                data = oliva_artifacts_v5.prepare(repo, case_id, session_id)
            elif action == "status":
                data = oliva_artifacts_v5.status(repo, case_id, session_id)
            elif action == "register":
                data = oliva_artifacts_v5.register(
                    repo, case_id, session_id, arguments["file"],
                    arguments["disposition"], arguments.get("evidence_ids"),
                    arguments.get("note", ""))
            elif action == "finalize":
                data = oliva_artifacts_v5.finalize(
                    repo, case_id, session_id, arguments.get("outcome", "completed"))
                # Best effort expiration of previous quarantined sessions.
                try:
                    data["quarantine_housekeeping"] = oliva_artifacts_v5.prune(repo)
                except (OSError, ValueError):
                    data["quarantine_housekeeping"] = {"status": "unavailable"}
            elif action == "restore":
                if (case_id != os.environ.get("OLIVA_CASE_ID") or
                        session_id != os.environ.get("OLIVA_SESSION_ID")):
                    raise ValueError("restore requires the same launcher-bound case and session")
                data = oliva_artifacts_v5.restore(repo, case_id, session_id)
            else:
                raise ValueError("Unsupported artifact action")
        elif canonical == "oliva_research":
            data = oliva_research_v52.lookup(
                Path(__file__).resolve().parent, arguments["source"],
                cve_id=arguments.get("cve_id", ""), keyword=arguments.get("keyword", ""),
                repository=arguments.get("repository", ""))
        elif canonical == "oliva_output":
            repo = Path(__file__).resolve().parent
            case_id = arguments.get("case_id") or os.environ.get("OLIVA_CASE_ID")
            session_id = arguments.get("session_id") or os.environ.get("OLIVA_SESSION_ID")
            if not case_id or not session_id:
                raise ValueError("case_id and session_id required without oliva_run")
            # A launcher-scoped session may not read another case's scratch.
            if os.environ.get("OLIVA_CASE_ID") and case_id != os.environ["OLIVA_CASE_ID"]:
                raise ValueError("case_id must match active launcher scope")
            if os.environ.get("OLIVA_SESSION_ID") and session_id != os.environ["OLIVA_SESSION_ID"]:
                raise ValueError("session_id must match active launcher scope")
            data = oliva_output_v52.inspect(
                repo, case_id, session_id, arguments["file"],
                mode=arguments.get("mode", "summary"),
                start_line=arguments.get("start_line", 1),
                max_lines=arguments.get("max_lines", 30))
        elif canonical == "oliva_case_evidence":
            repo = Path(__file__).resolve().parent
            case_id = os.environ.get("OLIVA_CASE_ID")
            session_id = os.environ.get("OLIVA_SESSION_ID")
            if not case_id or not session_id:
                raise ValueError("oliva_case_evidence requires an active launcher")
            data = oliva_case_evidence_v064.record(repo, case_id, session_id, arguments)
        elif canonical == "oliva_goals":
            repo = Path(__file__).resolve().parent
            case_id = arguments.get("case_id") or os.environ.get("OLIVA_CASE_ID")
            session_id = arguments.get("session_id") or os.environ.get("OLIVA_SESSION_ID")
            if not case_id or not session_id:
                raise ValueError("oliva_goals requires launcher case/session identity")
            if os.environ.get("OLIVA_CASE_ID") and case_id != os.environ["OLIVA_CASE_ID"]:
                raise ValueError("case_id must match active launcher")
            if os.environ.get("OLIVA_SESSION_ID") and session_id != os.environ["OLIVA_SESSION_ID"]:
                raise ValueError("session_id must match active launcher")
            data = oliva_goals_v04.operate(repo, case_id, session_id, arguments)
        elif canonical == "oliva_guard":
            repo = Path(__file__).resolve().parent
            case_id = arguments.get('case_id') or os.environ.get('OLIVA_CASE_ID')
            session_id = arguments.get('session_id') or os.environ.get('OLIVA_SESSION_ID')
            if not case_id or not session_id:
                raise ValueError('explicit case_id and session_id required when MCP lacks launcher environment')
            if os.environ.get('OLIVA_CASE_ID') and case_id != os.environ['OLIVA_CASE_ID']:
                raise ValueError('case_id must match active launcher')
            if os.environ.get('OLIVA_SESSION_ID') and session_id != os.environ['OLIVA_SESSION_ID']:
                raise ValueError('session_id must match active launcher')
            action = arguments['action']
            if action == 'status':
                data = oliva_guard_v53.review(repo, case_id, session_id)
            elif action == 'progress':
                data = oliva_guard_v53.verified_progress(repo, case_id, session_id,
                                                        arguments['evidence_id'])
            elif action == 'note':
                data = oliva_guard_v53.note(repo, case_id, session_id,
                                             arguments['kind'], seconds=arguments.get('seconds', 0))
            else:
                raise ValueError('invalid guard action')
        elif canonical == "oliva_diagnostics":
            data = oliva_approvals_v52.summary(Path(__file__).resolve().parent)
        elif name == "oliva_context":
            data = oliva_context.compact_status(
                lab_bridge.dispatch({"operation": "status"}), arguments.get("max_tokens", 550),
                mcp_binding=(os.environ.get("OLIVA_CASE_ID"), os.environ.get("OLIVA_SESSION_ID")))
        elif canonical == "oliva_checkpoint":
            if arguments.get("action", "load") == "save":
                if not isinstance(arguments.get("payload"), dict):
                    raise ValueError("payload is required for save")
                data = oliva_checkpoint_v2.save(
                    Path(__file__).resolve().parent, arguments["case_id"],
                    arguments["payload"], arguments.get("expected_revision"))
            else:
                data = oliva_checkpoint_v2.load(
                    Path(__file__).resolve().parent, arguments["case_id"],
                    arguments.get("mode", "summary"), arguments.get("max_items", 10))
        elif canonical == "oliva_progress":
            data = oliva_watch_v2.summarize(Path(__file__).resolve().parent,
                                            arguments.get("repeat_threshold", 3))
        elif canonical == "oliva_visual":
            if not isinstance(arguments.get("case_id"), str) or not isinstance(arguments.get("image_path"), str):
                raise ValueError("case_id and image_path are required")
            data = oliva_visual_v2.inspect(
                Path(__file__).resolve().parent, arguments["case_id"],
                arguments["image_path"], arguments.get("record", False),
                arguments.get("note", ""))
        else:
            since = (os.environ.get("OLIVA_EVIDENCE_SINCE")
                     if canonical in {"lab_http", "lab_web_http"} else None)
            request_args = evidence_window.request(arguments, since) if since else arguments
            data = lab_bridge.dispatch({"operation": operation, **request_args})
            if since:
                data = evidence_window.response(data, since)
        try:
            # Native client tools are not visible through this stdio MCP. Only
            # instrument when launcher context is actually propagated.
            repo = Path(__file__).resolve().parent
            local_case, local_session = os.environ.get('OLIVA_CASE_ID'), os.environ.get('OLIVA_SESSION_ID')
            if local_case and local_session:
                if canonical in {'lab_evidence', 'oliva_case_evidence'} and isinstance(data, dict) and data.get('evidence_id') and (data.get('target_id') == local_case or data.get('case_id') == local_case):
                    oliva_guard_v53.verified_progress(repo, local_case, local_session, data['evidence_id'])
                oliva_guard_v53.note_mcp(repo, local_case, local_session, canonical, arguments, data)
        except (OSError, ValueError, KeyError, TimeoutError, TypeError):
            pass
        try:
            oliva_watch_v2.record(Path(__file__).resolve().parent, canonical, arguments, data)
        except (OSError, ValueError, TypeError):
            pass  # Instrumentation must not break the original tool call.
        return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                "isError": False}
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError, IndexError, sqlite3.Error) as error:
        return {"content": [{"type": "text", "text": str(error)[:1200]}], "isError": True}


def response(request: dict[str, Any]) -> dict | None:
    method = request.get("method")
    identifier = request.get("id")
    if identifier is None:  # MCP notifications do not receive a response.
        return None
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": identifier, "result": {
            "protocolVersion": "2025-06-18", "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "oliv4strator-lab", "version": "0.1.0"},
            "instructions": (
                "Use the session-bound scope created by oliva_run; never inherit repository-global scope. "
                "Use oliva_goals to track each requested objective and verify completion only with case evidence. "
                "Resolve routine technical choices autonomously within the recorded scope; ask only for missing essential authorization or an out-of-policy action. "
                "Consulta lab_status.profile: LAB, BB-Web o BB-Code. "
                "En BB-Web usa la política del programa para todo el tráfico, incluso con herramientas nativas. "
                "En BB-Code verifica repositorio y versión; prueba el código localmente con controles. "
                "Explora varias hipótesis con controles; "
                "limita a una o dos pruebas solo la verificación final de cada candidata fuerte. "
                "El MCP aplica las cabeceras de identidad requeridas por el perfil. "
                "Consulta lab_attempts antes de repetir pruebas; "
                "lab_preflight verifica rutas y listeners de callback. El foco es orientativo. "
                "Use oliva_research for public NVD and GitHub reference metadata; it is distinct from target scope. "
                "Do not expand target scope for reference sites or download/execute third-party code without review. "
                "Use oliva_output for bounded results already saved in the managed workspace. "
                "Check oliva_guard session preflight and evidence progress; review rather than retry after repeated identical results or long waits. "
                "Prefer equivalent, non-interactive CLI for reliability; use GUI only when necessary. "
                "Client permission prompts remain authoritative."
            )}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": identifier, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": identifier, "result": {"tools": oliva_mcp_catalog.visible(TOOLS)}}
    if method == "tools/call":
        params = request.get("params") or {}
        # Journal a start event before calling. If the server hangs, a missing
        # finish event pinpoints the incomplete operation without exposing data.
        marker = None
        failed = True
        repo = Path(__file__).resolve().parent
        try:
            try:
                marker = oliva_mcp_lifecycle.start(repo, str(params.get("name", "")))
            except (OSError, ValueError):
                pass  # Diagnostics must never stop an MCP request.
            result = call(params.get("name", ""), params.get("arguments", {}))
            failed = bool(result.get("isError", False))
            return {"jsonrpc": "2.0", "id": identifier, "result": result}
        finally:
            try:
                oliva_mcp_lifecycle.finish(repo, marker, error=failed)
            except (OSError, ValueError):
                pass
    return {"jsonrpc": "2.0", "id": identifier,
            "error": {"code": -32601, "message": f"Método desconocido: {method}"}}


def serve() -> None:
    for line in sys.stdin:
        try:
            item = json.loads(line)
            if not isinstance(item, dict):
                raise ValueError("Se esperaba un objeto JSON-RPC")
            result = response(item)
        except (ValueError, TypeError, KeyError) as error:
            result = {"jsonrpc": "2.0", "id": None,
                      "error": {"code": -32600, "message": str(error)[:500]}}
        if result is not None:
            sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve()
