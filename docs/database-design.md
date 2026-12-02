# Database Design

Supabase (Postgres) schema — the SQL source of truth is
`backend/migrations/001_initial_schema.sql`. Pydantic row models mirroring
these tables live in `backend/app/models/rows.py`. Money is `numeric(12, 2)`
everywhere; timestamps are `timestamptz` (UTC).

## Tables

| Table | Purpose |
|---|---|
| `users` | App profile for each auth user (1:1 with `auth.users`). Holds display name, email (nullable for phone-only sign-ups, unique when present), preferred language, and the legal-routing inputs `is_citizen_pr`, `worker_type`, `via_platform`, `service_category` (Act 872 Schedule), and `work_region` (Peninsular/Labuan, Sabah, Sarawak — see `002_profile_routing.sql`). |
| `job_submissions` | One raw job post / chat the worker submitted. `normalised_text` holds the **masked** text only (IC and bank numbers replaced with `[IC]` / `[BANK]`). `source_type`: text, image, audio, whatsapp. |
| `agreements` | The worker's agreement and its lifecycle state (`draft` → `awaiting_confirmation` → `confirmation_recorded` → … / `revision_pending` / `cancelled`). Points at the current version and the latest confirmed version. |
| `agreement_versions` | Immutable snapshots of the agreement's fields — every JobFields column plus `source_quotes` (jsonb) and `uncertain_fields`. `unique(agreement_id, version_number)`. Once `is_locked`, a trigger blocks UPDATE (DELETE stays open so user/agreement cascades still work). |
| `confirmation_records` | The hiring party's confirmation of a specific version. `confirmation_method` is `platform_link` or `user_submitted`. Stores only the **hash** of the token (never the raw token), plus expiry and evidence reference. |
| `risk_assessments` | Rule-based scam check for a submission: `assessment_status` (warning_signs_detected / more_information_required / no_warning_signs_identified), `risk_indicators` jsonb (`[{type, explanation, evidence}]`), and provider metadata. |
| `agreement_changes` | A detected change between two versions: original, `changed_fields` jsonb, and `review_status` (pending / accepted / rejected) for the worker's decision. `proposed_version_id` is null while pending — the proposal lives in `changed_fields`, and the new version row is created only after the worker accepts (FR-037). |
| `payments` | Payment tracking per agreement: `expected_amount`, `received_amount` (default 0), `payment_deadline`, and `payment_status` (pending / partially_paid / paid / overdue). |

## Row Level Security

RLS is enabled on **every** table. The backend uses the service_role key,
which bypasses RLS, and does its own ownership checks in application code.
For direct authenticated access (Supabase client from the frontend):

- `users`: a user can SELECT and UPDATE only their own row (`id = auth.uid()`).
- `job_submissions`, `agreements`: all operations only on rows they own
  (`user_id = auth.uid()`).
- `agreement_versions`, `agreement_changes`, `payments`: reachable only when
  the parent `agreements` row belongs to the caller (join on `agreement_id`).
- `confirmation_records`: reachable only through the parent
  `agreement_versions` → `agreements` chain owned by the caller.
- `risk_assessments`: reachable only when the parent `job_submissions` row
  belongs to the caller.

**No public policies exist.** Unauthenticated flows — the confirm page opened
from the link sent to the hiring party — go through backend endpoints, never
direct table access.

## Maintenance notes

- A trigger on `auth.users` INSERT auto-creates the matching `users` row
  (`on_auth_user_created` → `handle_new_auth_user()`). It handles phone-only
  sign-ups: `users.email` is nullable, so a missing email doesn't fail the
  insert.
- `trg_agreement_versions_no_update_locked` blocks UPDATE on rows where
  `is_locked` is true (`block_locked_version_update()` reads `OLD.is_locked`
  directly). DELETE is intentionally not blocked, so cascading deletes of
  agreements and users still work.
- `trg_users_set_updated_at` and `trg_agreements_set_updated_at` refresh
  `updated_at` on every UPDATE (`set_updated_at()`).
- `agreements.current_version_id` / `latest_confirmed_version_id` reference
  `agreement_versions` with `on delete set null` (added after both tables
  exist, since the reference is circular).
- All user_id and agreement_id foreign keys cascade on delete, so deleting a
  user removes their whole data footprint.
- The migration is idempotent (`if not exists` / `drop … if exists` before
  create) and is safe to re-run in the Supabase SQL Editor.
