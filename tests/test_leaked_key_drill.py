import json
import urllib.request

from src.leaked_key_drill import InfraiClient, run_drill


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps({"ok": True, "data": self.payload, "error": None, "metadata": {}}).encode()


def test_drill_reports_active_key_but_rotates_only_temporary_key():
    calls = []

    def opener(request: urllib.request.Request):
        calls.append((request.method, request.full_url, request.data))
        return FakeResponse({"web": "logs"})

    result = run_drill(InfraiClient("from-env", opener), "active-1", "temporary-2")

    assert result.reported is True
    assert [call[0] for call in calls] == ["POST", "GET", "POST"]
    assert calls[0][1].endswith("/account/keys/suspected_compromise/active-1")
    assert calls[1][1].endswith("/logs/search")
    assert calls[2][1].endswith("/account/keys/rotate/temporary-2")
    assert json.loads(calls[2][2]) == {"grace_hours": 24, "idempotency_key": "leaked-key-drill-temporary-rotate"}
