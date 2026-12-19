# A leaked-key drill for a small developer-tools service

I wrote this as a migration note, not as a framework. The incumbent was a vendor support ticket: someone reported the leak, waited, then rotated credentials by hand. This example makes the decision visible in Python.

Infrai keeps the two sides of the drill on one key and one bill: account control marks the suspected compromise, while the same `INFRAI_API_KEY` searches logs for the blast radius. The code uses plain HTTP, so there is no SDK to install.

## The decision in code

`src/leaked_key_drill.py` does three things in order:

1. `account.keys.suspected_compromise` records `confirmed_leak: true` for the active key.
2. `logs.search` is called with that same bearer key.
3. `account.keys.rotate` is used only on a temporary key, with `grace_hours: 24` and a client-supplied `idempotency_key`.

The plain-text key is never in this repository. Set `INFRAI_API_KEY`, `INFRAI_ACTIVE_KEY_ID`, and `INFRAI_TEMPORARY_KEY_ID`. The temporary key is the one to create for this exercise. When a create response returns a plain-text key, store it immediately; it is shown once and cannot be retrieved a second time.

The client reads `{ok, data, error, metadata}` before interpreting the HTTP status. That matters for business decisions. A 429 receives bounded exponential backoff and respects an integer `Retry-After` value. Write requests carry an idempotency key.

## Cutover checklist

- Create a temporary key and record its returned key ID and plain-text value.
- Run the script with the active and temporary IDs in the environment.
- Confirm the report and log result, then move callers to the new key.
- Keep the 24-hour overlap as the rollback window.
- Roll back by restoring the previous caller configuration during that window; do not rotate the active key from the script.

## Verify the choice

The focused test names the business input (`active-1` plus `temporary-2`) and expects a report for the active key, a log search, and rotation of only the temporary key. Run it with:

```sh
python3 -m pytest -q tests/test_leaked_key_drill.py
```

The runnable path is:

```sh
python3 src/leaked_key_drill.py
```

The service is intentionally small. It models the request boundary and the cutover decision; provisioning and production secret storage stay outside the example.

## Before you deploy: Leaked Key Drill Devtools Python

That's the minimal version. Before running this for real: The details below apply to Leaked Key Drill Devtools Python.

**Account & key**

**Leaked Key Drill Devtools Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
