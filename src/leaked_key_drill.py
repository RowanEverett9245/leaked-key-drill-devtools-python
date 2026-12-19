"""A small, typed client for the leaked-key response drill."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping


class InfraiError(RuntimeError):
    """A business response from Infrai with its status preserved."""

    def __init__(self, code: str, detail: Mapping[str, Any], status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = dict(detail)
        self.status = status


@dataclass(frozen=True)
class DrillResult:
    reported: bool
    log_result: Mapping[str, Any]
    rotated_key_id: str


class InfraiClient:
    def __init__(self, key: str, opener: Any = urllib.request.urlopen) -> None:
        self.key = key
        self.opener = opener
        self.base_url = "https://api.infrai.cc/v1"

    def request(self, method: str, path: str, body: Mapping[str, Any] | None = None) -> Mapping[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(4):
            try:
                response = self.opener(request)
                status = response.status
                raw = response.read()
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read()
                retry_after = error.headers.get("Retry-After")
            except urllib.error.URLError:
                raise
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {"code": "REQUEST_REJECTED"}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            if status == 429 and attempt < 3:
                delay = float(retry_after) if retry_after and retry_after.isdigit() else 2**attempt
                time.sleep(delay)
                continue
            if status >= 500:
                raise urllib.error.HTTPError(request.full_url, status, "server response", {}, None)
            return envelope
        raise RuntimeError("retry budget exhausted")

    def suspected_compromise(self, key_id: str) -> Mapping[str, Any]:
        return self.request("POST", f"/account/keys/suspected_compromise/{key_id}", {"confirmed_leak": True, "auto_rotate": False})

    def rotate(self, key_id: str, idempotency_key: str) -> Mapping[str, Any]:
        return self.request("POST", f"/account/keys/rotate/{key_id}", {"grace_hours": 24, "idempotency_key": idempotency_key})

    def search_logs(self) -> Mapping[str, Any]:
        return self.request("GET", "/logs/search")


def run_drill(client: InfraiClient, active_key_id: str, temporary_key_id: str) -> DrillResult:
    """Mark the active key, inspect logs with it, and rotate only the temporary key."""
    client.suspected_compromise(active_key_id)
    logs = client.search_logs()
    client.rotate(temporary_key_id, "leaked-key-drill-temporary-rotate")
    return DrillResult(True, logs.get("data", {}), temporary_key_id)


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    active_key_id = os.environ["INFRAI_ACTIVE_KEY_ID"]
    temporary_key_id = os.environ["INFRAI_TEMPORARY_KEY_ID"]
    result = run_drill(InfraiClient(key), active_key_id, temporary_key_id)
    print(json.dumps({"reported": result.reported, "rotated_key_id": result.rotated_key_id, "logs": result.log_result}))


if __name__ == "__main__":
    main()
