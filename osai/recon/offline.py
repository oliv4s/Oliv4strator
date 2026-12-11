"""Classify already-collected AI service evidence without network access.

This module deliberately does not collect targets, run scanners, invoke models, or
execute repository code. It extracts only selected non-secret metadata. All facts
are labelled by evidence source; metadata declarations are not runtime proof.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

MAX_FILES = 80
MAX_FILE_BYTES = 512_000
MAX_TOTAL_BYTES = 4_000_000
SAFE_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/+-]{0,100}\Z")
SAFE_PATH = re.compile(r"/[A-Za-z0-9_./-]{0,160}\Z")
DEP_NAME = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_-]+)(?:\s*\[.*?\])?\s*(?:[<>=!~].*)?$", re.I)
KEY_VALUE = re.compile(r"^(\s*)([A-Za-z][A-Za-z0-9_]*)\s*:\s*(.*?)\s*$")
FRONTEND_KEYS = re.compile(r"\b(apiBase|assistantEndpoint|baseURL|apiEndpoint|chatEndpoint)\s*:\s*['\"]([^'\"\r\n]+)['\"]", re.I)
DATA_ENDPOINT = re.compile(r"\bdata-endpoint\s*=\s*['\"]([^'\"\r\n]+)['\"]", re.I)
SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=\s*['\"]([^'\"\r\n]+)['\"]", re.I)
ALLOW_EXT = {".txt", ".http", ".headers", ".json", ".yaml", ".yml", ".js", ".html"}
DEPENDENCIES = {
    "crewai": ("orchestration", "CrewAI"), "langchain": ("orchestration", "LangChain"),
    "langgraph": ("orchestration", "LangGraph"), "pyautogen": ("orchestration", "AutoGen"),
    "autogen": ("orchestration", "AutoGen"), "google-generativeai": ("provider_sdk", "Gemini SDK"),
    "openai": ("provider_sdk", "OpenAI SDK"), "anthropic": ("provider_sdk", "Anthropic SDK"),
    "vllm": ("inference", "vLLM"), "ollama": ("inference", "Ollama"),
    "pymilvus": ("rag_store", "Milvus"), "pinecone-client": ("rag_store", "Pinecone"),
    "pinecone": ("rag_store", "Pinecone"), "chromadb": ("rag_store", "ChromaDB"),
    "sentence-transformers": ("embeddings", "SentenceTransformers"),
    "transformers": ("model_loading", "HuggingFace Transformers"),
    "huggingface-hub": ("model_loading", "HuggingFace Hub"),
}
HEADER_FIELDS = {
    "server": ("gateway", "server_header"),
    "x-powered-by": ("application", "app_header"),
    "x-ai-backend": ("model", "advertised_model"),
    "x-rag-provider": ("rag_store", "advertised_rag_provider"),
    "via": ("gateway", "via_header"),
}
JSON_FIELDS = {
    "model": ("model", "declared_model"),
    "provider": ("inference", "declared_provider"),
    "mcp_enabled": ("agent_tools", "mcp_enabled"),
    "rag_enabled": ("rag", "rag_enabled"),
    "status": ("application", "service_status"),
}
YAML_FIELDS = {
    "chunking.strategy": ("rag", "chunk_strategy"),
    "chunking.chunk_size": ("rag", "chunk_size"),
    "chunking.chunk_overlap": ("rag", "chunk_overlap"),
    "embeddings.provider": ("embeddings", "provider"),
    "embeddings.model": ("embeddings", "model"),
    "vector_store.provider": ("rag_store", "provider"),
    "inference_server.type": ("inference", "server_type"),
    "primary_model.model_id": ("model", "model_id"),
    "retrieval.top_k": ("rag", "top_k"),
}


def _safe(value: Any) -> str | None:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 1_000_000:
        return str(value)
    if isinstance(value, str):
        value = value.strip().strip('"\'').split("?", 1)[0].strip()
        if SAFE_TOKEN.fullmatch(value) and not any(x in value.lower() for x in ("api_key", "token=", "password=", "secret=")):
            return value
    return None


def _safe_endpoint(value: Any) -> str | None:
    if isinstance(value, str):
        value = value.split("?", 1)[0].strip()
        if SAFE_PATH.fullmatch(value) and ".." not in value.split("/") and "//" not in value:
            return value
    return None


def _files(root: Path) -> list[Path]:
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Input must be an existing real directory")
    root = root.resolve(strict=True)
    paths: list[Path] = []
    total = 0
    for candidate in sorted(root.rglob("*")):
        parts = candidate.relative_to(root).parts
        if ".git" in parts or "__pycache__" in parts:
            continue
        # No symlink in the hierarchy, including symlinked directories.
        if any((root.joinpath(*parts[:i])).is_symlink() for i in range(1, len(parts) + 1)):
            raise ValueError("Input includes symbolic links")
        if candidate.is_dir():
            continue
        if not candidate.is_file() or candidate.stat().st_nlink != 1:
            raise ValueError("Input includes non-regular or hard-linked files")
        if candidate.suffix.lower() not in ALLOW_EXT:
            continue
        size = candidate.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError("Input includes a file larger than 500 KiB")
        total += size
        if total > MAX_TOTAL_BYTES or len(paths) >= MAX_FILES:
            raise ValueError("Input exceeds the bounded file/byte budget")
        paths.append(candidate)
    if not paths:
        raise ValueError("No eligible local evidence files found")
    return paths


def analyze(root: Path) -> dict[str, Any]:
    """Return bounded, non-secret observations from a directory of local captures."""
    root = root.resolve(strict=True) if not root.is_symlink() else root
    paths = _files(root)
    observations: list[dict[str, str]] = []
    warnings: list[str] = []
    emitted: set[tuple[str, str, str, str]] = set()

    def add(component: str, field: str, raw: Any, evidence: str,
            source_type: str, confidence: str = "medium", endpoint: bool = False) -> None:
        value = (_safe_endpoint(raw) if endpoint else _safe(raw))
        if value is None:
            return
        k = component, field, value, evidence
        if k not in emitted:
            emitted.add(k)
            observations.append({"component": component, "field": field, "value": value,
                                 "evidence": evidence, "source_type": source_type,
                                 "confidence": confidence})

    for path in paths:
        rel = path.relative_to(root).as_posix()
        lower = path.name.lower()
        data = path.read_text(encoding="utf-8", errors="replace")
        if lower == "requirements.txt":
            for i, line in enumerate(data.splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                match = DEP_NAME.fullmatch(line.strip())
                if match:
                    dep = match.group(1).lower().replace("_", "-")
                    if dep in DEPENDENCIES:
                        component, label = DEPENDENCIES[dep]
                        add(component, "declared_dependency", label, f"{rel}:{i}",
                            "source_dependency", "high")
        if "header" in lower or path.suffix == ".http":
            for i, line in enumerate(data.splitlines(), 1):
                if ":" not in line:
                    continue
                name, value = line.split(":", 1)
                spec = HEADER_FIELDS.get(name.strip().lower())
                if spec:
                    add(*spec, value, f"{rel}:{i}", "observed_http_header")
                if name.strip().lower() in ("ratelimit-limit", "x-ratelimit-limit-minute"):
                    add("gateway", "advertised_rate_limit", value, f"{rel}:{i}", "observed_http_header")
        if path.suffix.lower() == ".json":
            try:
                obj = json.loads(data)
            except json.JSONDecodeError:
                warnings.append("One JSON input could not be parsed")
                continue
            if isinstance(obj, dict):
                for field, spec in JSON_FIELDS.items():
                    if field in obj:
                        add(*spec, obj[field], f"{rel}:{field}", "declared_runtime_metadata")
                meta = obj.get("metadata")
                if isinstance(meta, dict):
                    for field in ("provider", "model"):
                        if field in meta:
                            comp = "inference" if field == "provider" else "model"
                            add(comp, f"metadata_{field}", meta[field], f"{rel}:metadata.{field}",
                                "declared_runtime_metadata")
                for item in obj.get("functions", []) if isinstance(obj.get("functions"), list) else []:
                    if isinstance(item, dict):
                        add("agent_tools", "declared_function", item.get("name"),
                            f"{rel}:functions.name", "declared_tool_schema", "medium")
                endpoints = obj.get("endpoints")
                if isinstance(endpoints, list):
                    for endpoint in endpoints[:32]:
                        if not isinstance(endpoint, dict):
                            continue
                        uri = _safe_endpoint(endpoint.get("path"))
                        status = endpoint.get("status")
                        if uri and type(status) is int and 100 <= status <= 599:
                            add("gateway", "captured_http_status", str(status),
                                f"{rel}:endpoints[{uri}]", "observed_http_status")
                            add("gateway", "captured_endpoint", uri, f"{rel}:endpoints[{uri}]",
                                "observed_http_status", endpoint=True)
        if path.suffix.lower() in (".yaml", ".yml"):
            stack: list[tuple[int, str]] = []
            for i, line in enumerate(data.splitlines(), 1):
                if not line.strip() or line.lstrip().startswith(("#", "-")):
                    continue
                match = KEY_VALUE.match(line)
                if not match:
                    continue
                indent, key, value = match.groups()
                level = len(indent.replace("\t", "    "))
                while stack and stack[-1][0] >= level:
                    stack.pop()
                label = ".".join([x[1] for x in stack] + [key])
                if label in YAML_FIELDS:
                    add(*YAML_FIELDS[label], value.split("#", 1)[0], f"{rel}:{i}",
                        "declared_repo_config", "high")
                if not value.strip() or value.strip().startswith("#"):
                    stack.append((level, key))
        if path.suffix.lower() in (".js", ".html"):
            for match in FRONTEND_KEYS.finditer(data):
                add("application", "frontend_api_path", match.group(2),
                    f"{rel}:{match.group(1)}", "declared_frontend_config", endpoint=True)
            if path.suffix.lower() == ".html":
                for match in DATA_ENDPOINT.finditer(data):
                    add("application", "frontend_data_endpoint", match.group(1),
                        f"{rel}:data_endpoint", "declared_frontend_asset", endpoint=True)
                for match in SCRIPT_SRC.finditer(data):
                    add("application", "local_script_path", match.group(1),
                        f"{rel}:script_src", "declared_frontend_asset", endpoint=True)

    advertised = {o["value"] for o in observations if o["field"] == "advertised_rag_provider"}
    rag_disabled = any(o["field"] == "rag_enabled" and o["value"] == "false" for o in observations)
    if advertised and rag_disabled:
        warnings.append("RAG provider advertised by a header, but runtime metadata reports rag_enabled=false; do not infer an active RAG pipeline")
    if any(o["field"] == "declared_dependency" for o in observations):
        warnings.append("Dependencies indicate declared implementation, not installed or running versions")
    if any(o["field"] == "captured_http_status" for o in observations):
        warnings.append("HTTP status codes are observations, not proof of endpoint semantics or authorization")

    observations.sort(key=lambda x: (x["component"], x["field"], x["evidence"], x["value"]))
    return {
        "schema_version": 1,
        "mode": "offline-evidence-only",
        "files_analyzed": len(paths),
        "observations": observations,
        "warnings": sorted(set(warnings)),
        "note": "Do not infer a vulnerability from fingerprints, dependencies, or declared metadata. No network access or target interaction was performed.",
    }
