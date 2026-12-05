"""End-to-end smoke test against a REAL running server and Supabase.

Not part of pytest — run it manually once the stack is up:

    cd backend
    uvicorn app.main:app --reload            # in another terminal
    python scripts/smoke_test.py             # defaults to http://localhost:8000
    python scripts/smoke_test.py --base-url https://dahjanji-backend.onrender.com

The target can also be set with the BASE_URL or SMOKE_BASE_URL environment
variable (the --base-url argument wins over both).

Requires TEST_EMAIL / TEST_PASSWORD (and the Supabase creds) in backend/.env.
The test user is created on the fly if it does not exist yet (Supabase
sign-up), or signs in if it does.

Prints one line per step with the status code and pass/fail. Never prints
tokens, passwords, or full response bodies.
"""

import argparse
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings  # noqa: E402

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _resolve_base_url(argv: list[str]) -> str:
    """--base-url argument > BASE_URL env > SMOKE_BASE_URL env > localhost."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--base-url", default=None)
    args, _ = parser.parse_known_args(argv)
    if args.base_url:
        return args.base_url.rstrip("/")
    return (
        os.environ.get("BASE_URL") or os.environ.get("SMOKE_BASE_URL") or "http://localhost:8000"
    ).rstrip("/")


BASE_URL = _resolve_base_url(sys.argv[1:])

SAMPLE_TEXT = (
    "Hi Aina, Sabtu 13 Dis ada wedding kat Dewan Seri Kembangan. Crew 8am-6pm, "
    "RM120 sehari, bayar lepas event via bank transfer. Pakai baju hitam. "
    "Untuk rekod, IC saya 990101-14-5678."
)

_results: list[tuple[str, int, bool]] = []


def _step(name: str, status_code: int, ok: bool) -> None:
    mark = "PASS" if ok else "FAIL"
    print(f"{mark}  {name:<42} {status_code}")
    _results.append((name, status_code, ok))


def _expect(name: str, response: httpx.Response, *codes: int) -> bool:
    ok = response.status_code in codes
    _step(name, response.status_code, ok)
    return ok


def _get_tokens(email_env: str, password_env: str, label: str) -> tuple[str, str] | None:
    """Sign up (if new) or sign in a test user; return (access_token, user_id)."""
    settings = get_settings()
    email = os.environ.get(email_env, "")
    password = os.environ.get(password_env, "")
    if not email or not password:
        print(f"FAIL  {email_env} / {password_env} missing from .env")
        return None

    auth_url = f"{settings.supabase_url}/auth/v1"
    headers = {"apikey": settings.supabase_anon_key, "Content-Type": "application/json"}
    body = {"email": email, "password": password}

    # Try sign-in first; fall back to sign-up for a brand-new test user.
    for endpoint in ("token", "signup"):
        try:
            r = httpx.post(
                f"{auth_url}/{endpoint}",
                params={"grant_type": "password"} if endpoint == "token" else None,
                headers=headers,
                json=body,
                timeout=15,
            )
        except httpx.HTTPError as exc:
            print(f"FAIL  auth {label} ({endpoint}) unreachable: {type(exc).__name__}")
            return None
        if r.status_code == 200:
            data = r.json()
            if "access_token" in data:
                return data["access_token"], data["user"]["id"]
            # Signup 200 without a session (email confirmation on): the user
            # row exists now, so sign in for the session.
            if endpoint == "signup":
                continue
            break
        if endpoint == "token" and r.status_code in (400, 401, 422):
            continue  # wrong password vs. unknown user: try signup
        # Anything else (e.g. signup says 'already registered'): report and stop.
        reason = r.json().get("msg") or r.json().get("error_description") or "unknown"
        print(f"FAIL  auth {label} ({endpoint}) {r.status_code}: {reason}")
        return None
    # Sessionless signup happened: one sign-in attempt to get the token.
    try:
        r = httpx.post(
            f"{auth_url}/token",
            params={"grant_type": "password"},
            headers=headers,
            json=body,
            timeout=15,
        )
    except httpx.HTTPError as exc:
        print(f"FAIL  auth {label} (post-signup sign-in) unreachable: {type(exc).__name__}")
        return None
    if r.status_code == 200 and "access_token" in r.json():
        data = r.json()
        return data["access_token"], data["user"]["id"]
    print(
        f"FAIL  auth {label}: signed up but cannot sign in "
        f"({r.status_code}; email confirmation may be required)"
    )
    return None


def _get_tokens_main_user() -> tuple[str, str] | None:
    return _get_tokens("TEST_EMAIL", "TEST_PASSWORD", "main user")


def main() -> int:
    print(f"smoke test against {BASE_URL}\n")

    try:
        health = httpx.get(f"{BASE_URL}/api/v1/health", timeout=10)
    except httpx.HTTPError as exc:
        print(f"FAIL  GET /api/v1/health  unreachable: {type(exc).__name__}")
        print("\nserver not healthy — aborting (is it running? set SMOKE_BASE_URL)")
        return 1
    if not _expect("GET /api/v1/health", health, 200):
        print("\nserver not healthy — aborting")
        return 1

    creds = _get_tokens_main_user()
    if creds is None:
        return 1
    token, user_id = creds
    auth = {"Authorization": f"Bearer {token}"}

    # 1. analyse a job post (with an IC number that must be stored masked)
    r = httpx.post(
        f"{BASE_URL}/api/v1/jobs/analyse",
        headers=auth,
        json={"text": SAMPLE_TEXT, "source_type": "text"},
        timeout=60,
    )
    if not _expect("POST /api/v1/jobs/analyse", r, 200):
        return 1
    job = r.json()
    job_id = job["job_id"]

    # The extractor is mocked and ignores the input, so the response can't
    # prove masking. Read the stored row with the service-role client instead.
    try:
        from app.core.db import get_supabase

        row = (
            get_supabase()
            .table("job_submissions")
            .select("normalised_text")
            .eq("id", job_id)
            .limit(1)
            .execute()
            .data
        )
        stored = row[0]["normalised_text"] if row else ""
        ok = "[IC]" in stored and "990101" not in stored
        _step("  -> IC masked in stored text", 200, ok)
    except Exception as exc:
        _step("  -> IC masked in stored text", 0, False)
        print(f"      (db read failed: {type(exc).__name__})")

    # 2. read it back
    r = httpx.get(f"{BASE_URL}/api/v1/jobs/{job_id}", headers=auth, timeout=15)
    if not _expect("GET /api/v1/jobs/{id}", r, 200):
        return 1
    ok = r.json()["job_id"] == job_id
    _step("  -> same job returned", 200, ok)

    # 3. create an agreement from the analysed fields
    r = httpx.post(
        f"{BASE_URL}/api/v1/agreements",
        headers=auth,
        json={"job_id": job_id, "fields": job["fields"]},
        timeout=30,
    )
    if not _expect("POST /api/v1/agreements", r, 200):
        return 1
    card = r.json()
    agreement_id = card["agreement_id"]
    ok = card["version"] == 1 and card["status"] == "draft"
    _step("  -> v1 draft created", 200, ok)

    # 4. list agreements
    r = httpx.get(f"{BASE_URL}/api/v1/agreements", headers=auth, timeout=15)
    _expect("GET /api/v1/agreements", r, 200)
    if r.status_code == 200:
        ok = any(a["id"] == agreement_id for a in r.json())
        _step("  -> new agreement in list", 200, ok)

    # 5. single agreement
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}", headers=auth, timeout=15)
    _expect("GET /api/v1/agreements/{id}", r, 200)
    if r.status_code == 200:
        ok = r.json()["fields"]["job_title"] is not None
        _step("  -> current version embedded", 200, ok)

    # 6. patch the draft (change payment_amount)
    fields = card["fields"]
    fields["payment_amount"] = "150.00"
    r = httpx.patch(
        f"{BASE_URL}/api/v1/agreements/{agreement_id}/draft",
        headers=auth,
        json={"fields": fields},
        timeout=30,
    )
    _expect("PATCH /api/v1/agreements/{id}/draft", r, 200)
    if r.status_code == 200:
        ok = r.json()["fields"]["payment_amount"] == "150.00"
        _step("  -> payment_amount updated", 200, ok)

    # 7. versions
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}/versions", headers=auth, timeout=15)
    _expect("GET /api/v1/agreements/{id}/versions", r, 200)
    if r.status_code == 200:
        ok = [v["version_number"] for v in r.json()] == [1]
        _step("  -> one version, newest first", 200, ok)

    # 7b. clarification message for the missing fields (BM and EN)
    for lang in ("ms", "en"):
        r = httpx.post(
            f"{BASE_URL}/api/v1/jobs/{job_id}/clarification",
            headers=auth,
            json={"language": lang},
            timeout=30,
        )
        _expect(f"POST /jobs/{{id}}/clarification ({lang})", r, 200)
        if r.status_code == 200:
            body = r.json()
            ok = body["missing_fields"] and body["message"]
            _step(f"  -> {lang} template lists missing fields", 200, ok)

    # 8. create a confirmation link (raw token appears once, in the URL)
    r = httpx.post(
        f"{BASE_URL}/api/v1/agreements/{agreement_id}/confirmation", headers=auth, timeout=30
    )
    if not _expect("POST /agreements/{id}/confirmation", r, 200):
        return _finish()
    confirm_url = r.json()["confirm_url"]
    token = confirm_url.rsplit("/", 1)[-1]

    # 9. public confirm view (no auth)
    r = httpx.get(f"{BASE_URL}/api/v1/confirm/{token}", timeout=15)
    _expect("GET /confirm/{token} (public)", r, 200)
    if r.status_code == 200:
        ok = "job_title" in r.json() and "agreement_id" not in r.json()
        _step("  -> limited fields only", 200, ok)

    # 10. public acknowledge
    r = httpx.post(f"{BASE_URL}/api/v1/confirm/{token}", json={"action": "acknowledge"}, timeout=30)
    _expect("POST /confirm/{token} acknowledge", r, 200)

    # 11. the token is now used
    r = httpx.get(f"{BASE_URL}/api/v1/confirm/{token}", timeout=15)
    _expect("GET /confirm/{token} after use (404)", r, 404)

    # 12. the agreement moved to confirmation_recorded
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}", headers=auth, timeout=15)
    _expect("GET /api/v1/agreements/{id}", r, 200)
    if r.status_code == 200:
        ok = r.json()["status"] == "confirmation_recorded"
        _step("  -> status confirmation_recorded", 200, ok)

    # 13. the version is locked -> PATCH draft must now 409
    r = httpx.patch(
        f"{BASE_URL}/api/v1/agreements/{agreement_id}/draft",
        headers=auth,
        json={"fields": fields},
        timeout=30,
    )
    _expect("PATCH draft after confirm (409)", r, 409)

    # 14. change detection: analyse a revision message against the confirmed
    # version. NOTE: the mock extractor returns fixed fields identical to the
    # confirmed terms, so real change detection needs the ILMU provider —
    # this step exercises the endpoint flow (and normally reports no changes).
    r = httpx.post(
        f"{BASE_URL}/api/v1/agreements/{agreement_id}/changes/analyse",
        headers=auth,
        json={"text": "Update: bayaran jadi RM150 sehari, masa kerja 9am-6pm."},
        timeout=60,
    )
    _expect("POST /agreements/{id}/changes/analyse", r, 200)
    change_id = None
    if r.status_code == 200:
        body = r.json()
        change_id = body.get("change_id")
        ok = isinstance(body["changes"], list)
        _step(f"  -> {len(body['changes'])} change(s) reported", 200, ok)

    # 15. accept the change if one was returned (creates the next version)
    if change_id:
        r = httpx.post(
            f"{BASE_URL}/api/v1/agreements/{agreement_id}/revisions",
            headers=auth,
            json={"change_id": change_id, "decision": "accept"},
            timeout=30,
        )
        _expect("POST /agreements/{id}/revisions (accept)", r, 200)
        if r.status_code == 200:
            ok = r.json()["version"] is not None
            _step("  -> new version created", 200, ok)

    # 16. list the changes
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}/changes", headers=auth, timeout=15)
    _expect("GET /agreements/{id}/changes", r, 200)

    # 17. version history reflects any accepted revision
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}/versions", headers=auth, timeout=15)
    _expect("GET /agreements/{id}/versions (final)", r, 200)
    if r.status_code == 200:
        numbers = [v["version_number"] for v in r.json()]
        ok = numbers == sorted(numbers, reverse=True) and numbers[0] >= 1
        _step("  -> versions newest first", 200, ok)

    # 18. profile: PATCH /me (with a WhatsApp phone) then GET /rights authed
    r = httpx.patch(
        f"{BASE_URL}/api/v1/me",
        headers=auth,
        json={
            "display_name": "Aina Smoke",
            "is_citizen_pr": True,
            "worker_type": "per_job",
            "via_platform": True,
            "work_region": "peninsular_labuan",
            "whatsapp_phone": "+60 12-345 6789",
        },
        timeout=15,
    )
    _expect("PATCH /api/v1/me", r, 200)
    r = httpx.get(f"{BASE_URL}/api/v1/me", headers=auth, timeout=15)
    if _expect("GET /api/v1/me", r, 200):
        ok = r.json()["whatsapp_phone"] == "60123456789"  # normalised
        _step("  -> whatsapp_phone normalised", 200, ok)
    r = httpx.get(f"{BASE_URL}/api/v1/rights", headers=auth, timeout=15)
    _expect("GET /api/v1/rights (authed)", r, 200)
    if r.status_code == 200:
        ok = r.json()["routing"] == "gig_workers_act" and r.json()["reason"]
        _step("  -> profile routes to gig_workers_act", 200, ok)

    # 18b. upload: a small PNG. OCR is usually not configured in .env — a 503
    # with the "paste the text instead" detail counts as a pass (noted).
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 128
    r = httpx.post(
        f"{BASE_URL}/api/v1/jobs/upload",
        headers=auth,
        files={"file": ("screenshot.png", png, "image/png")},
        timeout=60,
    )
    if r.status_code == 200:
        _expect("POST /jobs/upload (image)", r, 200)
    elif r.status_code == 503:
        _step("POST /jobs/upload (image, 503: OCR not configured)", 503, True)
        print("      note: OCR not configured — 503 is the expected offline path")
    else:
        _expect("POST /jobs/upload (image)", r, 200)

    # 19. payments: partial then full payment on the confirmed agreement
    r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}/payments", headers=auth, timeout=15)
    if _expect("GET /agreements/{id}/payments", r, 200):
        expected = r.json()["expected_amount"]
        if r.json().get("payment_status") != "paid":
            r = httpx.post(
                f"{BASE_URL}/api/v1/agreements/{agreement_id}/payments",
                headers=auth,
                json={"amount_received": "50.00", "note": "partial"},
                timeout=15,
            )
            if _expect("POST /agreements/{id}/payments (partial)", r, 200):
                ok = r.json()["payment_status"] in ("partially_paid", "overdue")
                _step("  -> partial payment recorded", 200, ok)

            r = httpx.get(f"{BASE_URL}/api/v1/payments/outstanding", headers=auth, timeout=15)
            _expect("GET /payments/outstanding", r, 200)
            if r.status_code == 200:
                ok = any(str(a["agreement_id"]) == agreement_id for a in r.json())
                _step("  -> agreement in outstanding list", 200, ok)

            # full payment: whatever is still outstanding
            r = httpx.post(
                f"{BASE_URL}/api/v1/agreements/{agreement_id}/payments",
                headers=auth,
                json={"amount_received": expected},
                timeout=15,
            )
            if _expect("POST /agreements/{id}/payments (full)", r, 200):
                ok = r.json()["payment_status"] == "paid"
                _step("  -> fully paid", 200, ok)

    # 20. cross-user isolation: a second user must get 404 for user 1's records
    creds2 = _get_tokens("TEST_EMAIL_2", "TEST_PASSWORD_2", "second user")
    if creds2 is not None:
        token2, _user_id2 = creds2
        auth2 = {"Authorization": f"Bearer {token2}"}
        r = httpx.get(f"{BASE_URL}/api/v1/agreements/{agreement_id}", headers=auth2, timeout=15)
        _expect("GET /agreements/{id} as user 2 (404)", r, 404)
        r = httpx.get(f"{BASE_URL}/api/v1/jobs/{job_id}", headers=auth2, timeout=15)
        _expect("GET /jobs/{id} as user 2 (404)", r, 404)
    else:
        _step("cross-user check (TEST_EMAIL_2 not configured)", 0, False)
        print("      note: add TEST_EMAIL_2 / TEST_PASSWORD_2 to .env to enable this check")

    return _finish()


def _finish() -> int:
    failed = [name for name, _, ok in _results if not ok]
    print(f"\n{len(_results) - len(failed)}/{len(_results)} steps passed")
    if failed:
        print("failed steps:")
        for name in failed:
            print(f"  - {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
