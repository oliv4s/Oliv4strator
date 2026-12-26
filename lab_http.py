"""HTTP requests bound to a scanned lab IP or one approved web origin."""

from __future__ import annotations

from http.cookies import SimpleCookie, CookieError
import http.client
import hashlib
import mimetypes
import os
import stat
import json
from pathlib import Path
import re
import ssl
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

import casebook


HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,251}(?::[0-9]{1,5})?\Z")
HEADER = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+\Z")
SESSION = re.compile(r"[A-Za-z0-9_-]{1,32}\Z")
MAX_BODY_BYTES = 16_384
FORM_FIELD = re.compile(r"[A-Za-z0-9_.-]{1,64}\Z")
REDIRECTS = {301, 302, 303, 307, 308}
SELECTED_HEADERS = {"content-type", "content-length", "location", "server", "www-authenticate",
                    "x-powered-by", "cache-control", "retry-after", "allow", "vary", "etag",
                    "access-control-allow-origin", "access-control-allow-credentials",
                    "access-control-allow-methods", "access-control-expose-headers",
                    "content-security-policy", "x-frame-options", "x-content-type-options"}


class BoundHTTPSConnection(http.client.HTTPSConnection):
    """Connect to the approved IP while using the requested vhost for TLS SNI."""

    def __init__(self, ip: str, port: int, sni: str, timeout: int):
        super().__init__(ip, port, timeout=timeout, context=ssl._create_unverified_context())
        self._sni = sni

    def connect(self) -> None:
        http.client.HTTPConnection.connect(self)
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self._sni)


def _host(value: object, ip: str) -> str:
    if value is None:
        return ip
    if not isinstance(value, str) or not HOST.fullmatch(value) or ".." in value:
        raise ValueError("Host virtual inválido")
    return value.lower()


def _path(value: object) -> str:
    if not isinstance(value, str) or not value.startswith("/") or value.startswith("//") or \
            "\\" in value or len(value) > 2048 or "\r" in value or "\n" in value:
        raise ValueError("Ruta HTTP inválida")
    return value


def _headers(value: object) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > 20:
        raise ValueError("Usa un máximo de 20 cabeceras")
    result = {}
    for key, item in value.items():
        if not isinstance(key, str) or not HEADER.fullmatch(key) or key.lower() in {"host", "cookie", "content-length"}:
            raise ValueError("Nombre de cabecera HTTP inválido o reservado")
        if not isinstance(item, str) or len(item) > 2000 or "\r" in item or "\n" in item:
            raise ValueError("Valor de cabecera HTTP inválido")
        result[key] = item
    return result


def _cookie_header(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 4096 or "\r" in value or "\n" in value:
        raise ValueError("Cookie inválida")
    return value


def _jar_path(root: Path, ip: str) -> Path:
    return casebook.case_dir(root, ip) / "http_sessions.json"


def _load_jar(root: Path, ip: str) -> dict:
    path = _jar_path(root, ip)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _session_key(session: str, host: str, port: int) -> str:
    return f"{session}|{host}|{port}"


def _update_cookies(jar: dict, key: str, response_headers: list[tuple[str, str]]) -> list[str]:
    current = jar.setdefault(key, {})
    for name, value in response_headers:
        if name.lower() != "set-cookie":
            continue
        parsed = SimpleCookie()
        try:
            parsed.load(value)
        except CookieError:
            continue
        for cookie_name, morsel in parsed.items():
            if len(cookie_name) <= 100 and len(morsel.value) <= 2000 and len(current) < 30:
                current[cookie_name] = morsel.value
    return sorted(current)


def _cookie_metadata(response_headers: list[tuple[str, str]]) -> list[dict]:
    """Show cookie names and attributes without disclosing session values."""
    result = []
    for header, value in response_headers:
        if header.lower() != "set-cookie":
            continue
        parsed = SimpleCookie()
        try:
            parsed.load(value)
        except CookieError:
            continue
        for name, morsel in parsed.items():
            if len(result) >= 30:
                return result
            result.append({"name": name[:100], "secure": bool(morsel["secure"]),
                           "httponly": bool(morsel["httponly"]),
                           "samesite": morsel["samesite"][:30],
                           "path": morsel["path"][:100], "domain": morsel["domain"][:100]})
    return result


def _multipart_upload(root: Path, upload: object) -> tuple[bytes, str, dict]:
    """Encode one file from the active managed workspace and optional form fields."""
    from harness.efficiency import artifacts as managed_artifacts, workspace
    import session_scope

    if not isinstance(upload, dict) or set(upload) - {"file", "field", "content_type", "fields"}:
        raise ValueError("upload must contain file and optional field, content_type, fields")
    identity = session_scope.identity()
    if identity is None:
        raise ValueError("Multipart upload requires a launcher-bound case and session")
    case_id, session_id = identity
    folder = workspace.location(root, case_id, session_id)
    workspace._directory(folder)
    marker = workspace._marker(folder, case_id, session_id)
    if marker.get("state", "active") != "active":
        raise ValueError("Restore the finalized workspace before uploading")
    relative = managed_artifacts._rel(upload.get("file"))
    source = folder / relative
    info = managed_artifacts._regular(source, folder)
    if info.st_size > MAX_BODY_BYTES:
        raise ValueError("Upload exceeds the existing HTTP body limit")
    field = upload.get("field", "file")
    if not isinstance(field, str) or not FORM_FIELD.fullmatch(field):
        raise ValueError("Invalid multipart field name")
    filename = source.name
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        raise ValueError("Invalid multipart filename")
    quoted_filename = filename.replace("\\", "\\\\").replace('"', '\\"')
    content_type = upload.get("content_type") or mimetypes.guess_type(filename)[0] or "application/octet-stream"
    _headers({"Content-Type": content_type})
    fields = upload.get("fields", {})
    if not isinstance(fields, dict) or len(fields) > 20:
        raise ValueError("Use at most 20 multipart form fields")
    if field in fields:
        raise ValueError("File field duplicates a text form field")
    boundary = "oliva-" + uuid4().hex
    chunks = []
    total = 0
    for name, value in fields.items():
        if not isinstance(name, str) or not FORM_FIELD.fullmatch(name) or not isinstance(value, str):
            raise ValueError("Multipart form fields require valid names and text values")
        encoded = (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
                   f'{value}\r\n').encode("utf-8")
        total += len(encoded)
        if total > MAX_BODY_BYTES:
            raise ValueError("Cuerpo HTTP demasiado grande")
        chunks.append(encoded)
    fd = os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or
                (opened.st_dev, opened.st_ino) != (info.st_dev, info.st_ino)):
            raise ValueError("Upload source changed during preparation")
        content = stream.read(MAX_BODY_BYTES + 1)
    chunks.extend([
        (f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; '
         f'filename="{quoted_filename}"\r\nContent-Type: {content_type}\r\n\r\n').encode("utf-8"),
        content, f'\r\n--{boundary}--\r\n'.encode("ascii"),
    ])
    total += sum(len(item) for item in chunks[len(fields):])
    if total > MAX_BODY_BYTES:
        raise ValueError("Cuerpo HTTP demasiado grande")
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}", {
        "filename": filename, "field": field, "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(), "form_fields": sorted(fields),
    }


def request(root: Path, artifacts: Path, ip: str, port: int, data: dict, *,
            web_origin: str | None = None, case_id: str | None = None,
            response_limit: int = 8_000_000, text_limit: int = 12_000,
            save_artifacts: bool = True, user_agent_suffix: str = "") -> dict:
    method = str(data.get("method", "GET")).upper()
    if method not in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}:
        raise ValueError("Método HTTP no permitido")
    path = _path(data.get("path", "/"))
    if web_origin is not None:
        approved = urlsplit(web_origin)
        approved_port = approved.port or (443 if approved.scheme == "https" else 80)
        if approved_port != port or approved.hostname != ip:
            raise ValueError("Origen web aprobado incoherente")
        host = approved.netloc
        if data.get("host") is not None and data["host"].lower() != host:
            raise ValueError("Host distinto del origen web aprobado; fija otro alcance")
        tls = approved.scheme == "https"
        if data.get("tls") is not None and data["tls"] is not tls:
            raise ValueError("El esquema HTTP(S) difiere del origen web aprobado")
    else:
        host = _host(data.get("host"), ip)
        tls = data.get("tls", port in {443, 8443})
    if type(tls) is not bool:
        raise ValueError("TLS inválido")
    verify_tls = data.get("tls_verify", True)
    if type(verify_tls) is not bool or (web_origin is None and "tls_verify" in data):
        raise ValueError("tls_verify solo se admite como booleano en retos web")
    body = data.get("body", "")
    if not isinstance(body, str) or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise ValueError("Cuerpo HTTP demasiado grande")
    extra_headers = _headers(data.get("headers"))
    wire_body = body.encode("utf-8")
    upload_info = None
    if data.get("upload") is not None:
        if method not in {"POST", "PUT", "PATCH"}:
            raise ValueError("Multipart uploads require POST, PUT or PATCH")
        if body:
            raise ValueError("Use upload or body in one request")
        if any(name.lower() == "content-type" for name in extra_headers):
            raise ValueError("Multipart Content-Type is generated automatically")
        wire_body, upload_type, upload_info = _multipart_upload(root, data["upload"])
        extra_headers["Content-Type"] = upload_type
    if not save_artifacts and data.get("save"):
        raise ValueError("Este perfil no permite guardar cuerpos de respuesta completos")
    cookie = _cookie_header(data.get("cookie"))
    session = data.get("session")
    if session is not None and (not isinstance(session, str) or not SESSION.fullmatch(session)):
        raise ValueError("Nombre de sesión HTTP inválido")
    follow = data.get("follow_redirects", False)
    if type(follow) is not bool:
        raise ValueError("follow_redirects debe ser booleano")
    jar = _load_jar(root, case_id or ip) if session else {}
    redirects = []
    result = {}
    for _ in range(4):
        if web_origin is not None:
            connection = (http.client.HTTPSConnection(ip, port, timeout=12,
                                                     context=ssl.create_default_context() if verify_tls else ssl._create_unverified_context())
                          if tls else http.client.HTTPConnection(ip, port, timeout=12))
        else:
            connection = (BoundHTTPSConnection(ip, port, host.split(":", 1)[0], 12)
                          if tls else http.client.HTTPConnection(ip, port, timeout=12))
        try:
            headers = {"Host": host, **extra_headers}
            user_agent = next((value for name, value in extra_headers.items()
                               if name.lower() == "user-agent"), "Oliv4strator/1")
            for name in list(headers):
                if name.lower() == "user-agent":
                    del headers[name]
            headers["User-Agent"] = user_agent.rstrip() + user_agent_suffix
            if wire_body and not any(key.lower() == "content-type" for key in headers):
                headers["Content-Type"] = "application/x-www-form-urlencoded"
            key = _session_key(session, host, port) if session else None
            if cookie is not None:
                headers["Cookie"] = cookie
            elif key and jar.get(key):
                headers["Cookie"] = "; ".join(f"{name}={value}" for name, value in jar[key].items())
            connection.request(method, path, body=wire_body if wire_body else None, headers=headers)
            response = connection.getresponse()
            content = response.read(response_limit + 1)
            truncated = len(content) > response_limit
            if truncated and response_limit == 8_000_000:
                raise ValueError("Respuesta mayor de 8 MB")
            if truncated:
                content = content[:response_limit]
            response_headers = response.getheaders()
            cookie_details = _cookie_metadata(response_headers)
            cookie_names = sorted({item["name"] for item in cookie_details})
            if key:
                _update_cookies(jar, key, response_headers)
            if session:
                casebook.atomic_json(_jar_path(root, case_id or ip), jar)
            selected = {name.lower(): value[:300] for name, value in response_headers
                        if name.lower() in SELECTED_HEADERS}
            result = {"port": port, "method": method, "path": path, "host": host, "tls": tls,
                      "status": response.status, "headers": selected, "bytes": len(content),
                      "text": content[:text_limit].decode("utf-8", "replace"),
                      "cookie_names": cookie_names, "cookie_attributes": cookie_details,
                      "redirect_chain": redirects.copy()}
            if upload_info is not None:
                result["upload"] = upload_info
            if truncated:
                result["response_capped"] = True
            if save_artifacts and (data.get("save") is True or len(content) > text_limit):
                artifacts.mkdir(exist_ok=True)
                identifier = uuid4().hex[:12]
                (artifacts / (identifier + ".bin")).write_bytes(content)
                result["artifact_id"] = identifier
                result["text_truncated"] = len(content) > text_limit
            elif len(content) > text_limit:
                result["text_truncated"] = True
            location = selected.get("location")
            if not (follow and method in {"GET", "HEAD"} and response.status in REDIRECTS and location and
                    len(redirects) < 3):
                return result
            current_url = ("https" if tls else "http") + "://" + host + path
            next_url = urlsplit(urljoin(current_url, location))
            next_tls = next_url.scheme == "https"
            next_port = next_url.port or (443 if next_tls else 80)
            if web_origin is not None and (next_url.scheme != approved.scheme or
                                           next_url.hostname != approved.hostname or
                                           next_port != approved_port):
                result["redirect_not_followed"] = "Otro origen web; solicita lab_scope antes de visitarlo"
                return result
            if next_url.scheme not in {"http", "https"} or next_port != port or next_tls != tls:
                result["redirect_not_followed"] = "El destino cambia de esquema o puerto; escanéalo y solicítalo por separado"
                return result
            next_host = approved.netloc if web_origin is not None else _host(next_url.netloc, ip)
            next_path = _path((next_url.path or "/") + ("?" + next_url.query if next_url.query else ""))
            redirects.append({"status": response.status, "location": location[:300]})
            host, path = next_host, next_path
            cookie = None
        finally:
            connection.close()
    return result
