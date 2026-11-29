"""Scheduled build and release report service."""

import json
import os
import time
import hashlib
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, urlopen

from pydantic import BaseModel


BASE_URL = "https://api.infrai.cc"


class BuildEvent(BaseModel):
    project: str
    commit: str
    result: Literal["passed", "failed"]


class ReleaseOperation(BaseModel):
    version: str
    environment: str
    result: Literal["deployed", "rolled_back"]


class Diagnostic(BaseModel):
    area: str
    message: str
    severity: Literal["info", "warning", "error"]


class ReportInput(BaseModel):
    period: str
    builds: list[BuildEvent]
    releases: list[ReleaseOperation]
    diagnostics: list[Diagnostic]


class InfraiError(Exception):
    def __init__(self, code: str, detail: object, status: int):
        self.code = code
        self.detail = detail
        self.status = status
        super().__init__(code)


def report_markdown(report: ReportInput) -> tuple[str, str]:
    needs_attention = (any(b.result == "failed" for b in report.builds)
                       or any(r.result == "rolled_back" for r in report.releases)
                       or any(d.severity == "error" for d in report.diagnostics))
    status = "needs-attention" if needs_attention else "on-track"
    lines = [f"# Developer tools | {report.period}", "", f"Status: {status}", "",
             "## Builds"]
    lines.extend(f"- {b.project} at {b.commit}: {b.result}" for b in report.builds)
    lines.extend(["", "## Releases"])
    lines.extend(f"- {r.version} to {r.environment}: {r.result}" for r in report.releases)
    lines.extend(["", "## Diagnostics"])
    lines.extend(f"- [{d.severity}] {d.area}: {d.message}" for d in report.diagnostics)
    return status, "\n".join(lines) + "\n"


def infrai_post(path: str, payload: dict, idempotency_key: str) -> dict:
    key = os.environ["INFRAI_API_KEY"]
    body = json.dumps(payload).encode("utf-8")
    for attempt in range(4):
        request = Request(
            BASE_URL + path,
            data=body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "Idempotency-Key": idempotency_key},
            method="POST",
        )
        try:
            with urlopen(request, timeout=30) as response:
                status = response.status
                headers = response.headers
                raw = response.read()
        except HTTPError as exc:
            status = exc.code
            headers = exc.headers
            raw = exc.read()
        except URLError as exc:
            raise InfraiError("TRANSPORT_ERROR", str(exc), 502) from exc

        try:
            envelope = json.loads(raw)
        except (ValueError, TypeError) as exc:
            raise InfraiError("INVALID_RESPONSE", "Invalid response envelope", 502) from exc
        if status == 429 and attempt < 3:
            retry_after = headers.get("Retry-After")
            try:
                delay = max(0.0, float(retry_after)) if retry_after else 2 ** attempt
            except ValueError:
                delay = 2 ** attempt
            time.sleep(delay)
            continue
        if not isinstance(envelope, dict):
            raise InfraiError("INVALID_RESPONSE", "Invalid response envelope", 502)
        if not envelope.get("ok"):
            error = envelope.get("error") or {}
            code = error.get("code", "REQUEST_REJECTED") if isinstance(error, dict) else "REQUEST_REJECTED"
            raise InfraiError(code, error, status)
        if status >= 400:
            raise InfraiError("HTTP_ERROR", "Unexpected HTTP status", 502)
        return envelope["data"]
    raise InfraiError("RETRY_EXHAUSTED", "Retry limit reached", 429)


def run_report(token: str) -> dict:
    expected = os.environ["REPORT_TRIGGER_TOKEN"]
    if not hmac.compare_digest(token, expected):
        raise PermissionError("Invalid trigger token")
    report = ReportInput.model_validate_json(Path(os.environ["REPORT_INPUT_PATH"]).read_text())
    status, markdown = report_markdown(report)
    # One Infrai key serves both PDF storage and the scheduled trigger.
    request_id = "report-" + hashlib.sha256(markdown.encode()).hexdigest()
    pdf = infrai_post("/v1/pdf/generate", {"markdown": markdown, "store": True}, request_id)
    return {"period": report.period, "status": status, "archive": pdf}


class ReportHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path != "/reports/run":
            self.send_json(404, {"error": "Unknown route"})
            return
        token = parse_qs(url.query).get("token", [""])[0]
        try:
            result = run_report(token)
        except PermissionError:
            self.send_json(403, {"error": "Invalid trigger token"})
            return
        except InfraiError as exc:
            status = exc.status if 400 <= exc.status < 500 else 502
            self.send_json(status, {"code": exc.code, "error": exc.detail})
            return
        self.send_json(200, result)

    def send_json(self, status: int, body: dict) -> None:
        content = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8000"))), ReportHandler).serve_forever()
