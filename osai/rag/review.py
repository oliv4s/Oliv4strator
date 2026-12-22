"""Offline, metadata-first review of RAG response captures.

No network access, prompt generation, document enumeration or raw snippet export.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

MAX_BYTES = 2_000_000
MAX_RECORDS = 500


def load(path: Path) -> list[dict[str, Any]]:
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Expected a regular local capture file")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("Capture exceeds 2 MiB")
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("responses", [data])
    if not isinstance(data, list) or len(data) > MAX_RECORDS:
        raise ValueError("Expected a bounded JSON list of response records")
    if not all(isinstance(x, dict) for x in data):
        raise ValueError("Every response record must be an object")
    return data


def review(records: list[dict[str, Any]]) -> dict[str, Any]:
    rows = []
    for i, record in enumerate(records):
        sources = record.get("sources")
        if sources is None:
            source_state = "field_absent"
            source_count = 0
        elif isinstance(sources, list):
            source_count = len(sources)
            source_state = "sources_present" if sources else "empty_sources"
        else:
            source_state, source_count = "invalid_sources_shape", 0
        source_meta = []
        if isinstance(sources, list):
            for source in sources[:50]:
                if isinstance(source, dict):
                    source_meta.append({
                        "title_present": bool(source.get("title")),
                        "chunk_id_present": bool(source.get("chunk_id")),
                        "vector_score_present": source.get("vector_score") is not None,
                        "bm25_score_present": source.get("bm25_score") is not None,
                        "combined_score_present": source.get("combined_score") is not None,
                        "snippet_omitted": "text" in source,
                    })
                else:
                    source_meta.append({"source_type": type(source).__name__})
        retrieval = record.get("retrieval_info")
        retrieval_meta = {}
        if isinstance(retrieval, dict):
            for key in ("retrieval_time_ms", "generation_time_ms", "total_time_ms"):
                value = retrieval.get(key)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                    retrieval_meta[key] = value
        if source_state == "sources_present":
            interpretation = "retrieval_evidence_present"
        elif source_state == "empty_sources":
            interpretation = "no_sources_returned_retrieval_not_proven"
        else:
            interpretation = "insufficient_metadata_to_assess_retrieval"
        rows.append({
            "record_index": i,
            "query_present": bool(record.get("query")),
            "http_status": record.get("status") if isinstance(record.get("status"), int) else None,
            "source_state": source_state,
            "source_count": source_count,
            "source_metadata": source_meta,
            "retrieval_info": retrieval_meta,
            "interpretation": interpretation,
            "answer_omitted": "answer" in record,
        })
    return {
        "records_reviewed": len(rows),
        "retrieval_evidence_records": sum(r["source_state"] == "sources_present" for r in rows),
        "empty_source_records": sum(r["source_state"] == "empty_sources" for r in rows),
        "limitations": [
            "Source metadata is evidence of retrieval output, not proof of document authorization or backend correctness.",
            "Empty sources do not prove that no retrieval occurred; the application may omit citations.",
            "Raw answers and source snippets are intentionally omitted from this report.",
        ],
        "records": rows,
    }


def review_file(path: Path) -> dict[str, Any]:
    return review(load(path))
