-- 001_initial_schema.sql — Dah Janji initial Supabase (Postgres) schema.
-- Run top-to-bottom in the Supabase SQL Editor. Safe to re-run (idempotent).
--
-- Conventions:
--   * uuid primary keys, default gen_random_uuid()
--   * timestamptz everywhere (store UTC)
--   * money as numeric(12,2) — never float
--   * RLS on every table: users can only reach their own rows. No public
--     policies; the public confirm page is served by the backend with the
--     service_role key.

-- =====================================================================
-- Tables
-- =====================================================================

create table if not exists public.users (
    id                uuid primary key references auth.users(id) on delete cascade,
    display_name      text not null,
    -- Nullable: phone-only sign-ups have no email. Still unique when present.
    email             text unique,
    preferred_language text not null default 'ms',
    is_citizen_pr     boolean,
    worker_type       text check (worker_type in ('per_job', 'part_time_employee')),
    created_at        timestamptz not null default now(),
    updated_at        timestamptz not null default now()
);

create table if not exists public.job_submissions (
    id                uuid primary key default gen_random_uuid(),
    user_id           uuid not null references public.users(id) on delete cascade,
    source_type       text not null check (source_type in ('text', 'image', 'audio', 'whatsapp')),
    normalised_text   text,              -- masked text only: [IC] / [BANK] placeholders
    extracted_fields  jsonb,             -- extractor output (JobFields), saved on success
    processing_status text not null default 'received',
    created_at        timestamptz not null default now()
);

create table if not exists public.agreements (
    id                           uuid primary key default gen_random_uuid(),
    user_id                      uuid not null references public.users(id) on delete cascade,
    submission_id                uuid references public.job_submissions(id) on delete set null,
    status                       text not null default 'draft'
                                 check (status in (
                                     'draft', 'awaiting_confirmation', 'confirmation_recorded',
                                     'acknowledgement_submitted', 'revision_pending', 'cancelled'
                                 )),
    current_version_id           uuid,
    latest_confirmed_version_id  uuid,
    created_at                   timestamptz not null default now(),
    updated_at                   timestamptz not null default now()
);
-- FKs to agreement_versions are added after that table exists.

create table if not exists public.agreement_versions (
    id              uuid primary key default gen_random_uuid(),
    agreement_id    uuid not null references public.agreements(id) on delete cascade,
    version_number  integer not null check (version_number > 0),
    -- JobFields columns
    job_title        text,
    job_description  text,
    hiring_party     text,
    worker_name      text,
    work_date        date,
    start_time       time,
    end_time         time,
    working_duration text,
    work_location    text,
    responsibilities text,
    payment_amount   numeric(12, 2),
    payment_unit     text check (payment_unit in ('hour', 'day', 'week', 'month', 'job')),
    currency         text not null default 'MYR',
    payment_method   text check (payment_method in ('bank_transfer', 'cash', 'ewallet', 'other')),
    payment_deadline date,
    additional_terms text,
    benefits         text,
    source_quotes    jsonb not null default '{}'::jsonb,
    uncertain_fields text[] not null default '{}',
    -- End JobFields columns
    is_locked       boolean not null default false,
    created_at      timestamptz not null default now(),
    unique (agreement_id, version_number)
);

-- Circular references between agreements and agreement_versions: add now.
alter table public.agreements
    drop constraint if exists agreements_current_version_id_fkey;
alter table public.agreements
    add constraint agreements_current_version_id_fkey
    foreign key (current_version_id) references public.agreement_versions(id) on delete set null;

alter table public.agreements
    drop constraint if exists agreements_latest_confirmed_version_id_fkey;
alter table public.agreements
    add constraint agreements_latest_confirmed_version_id_fkey
    foreign key (latest_confirmed_version_id) references public.agreement_versions(id) on delete set null;

create table if not exists public.confirmation_records (
    id                    uuid primary key default gen_random_uuid(),
    agreement_version_id  uuid not null references public.agreement_versions(id) on delete cascade,
    confirmation_method   text not null check (confirmation_method in ('platform_link', 'user_submitted')),
    confirmation_status   text not null default 'pending',
    -- Hash only: the raw token lives solely in the link we send, never here.
    confirmation_token_hash text unique,
    token_expires_at      timestamptz,
    evidence_reference    text,
    confirmed_at          timestamptz,
    created_at            timestamptz not null default now()
);

create table if not exists public.risk_assessments (
    id                uuid primary key default gen_random_uuid(),
    submission_id     uuid not null references public.job_submissions(id) on delete cascade,
    assessment_status text not null check (assessment_status in (
        'warning_signs_detected', 'more_information_required', 'no_warning_signs_identified'
    )),
    risk_indicators   jsonb not null default '[]'::jsonb,  -- [{type, explanation, evidence}]
    explanation       text,
    provider_metadata jsonb not null default '{}'::jsonb,
    created_at        timestamptz not null default now()
);

create table if not exists public.agreement_changes (
    id                    uuid primary key default gen_random_uuid(),
    agreement_id          uuid not null references public.agreements(id) on delete cascade,
    original_version_id   uuid not null references public.agreement_versions(id) on delete cascade,
    -- Null while the change is pending: the proposal lives in changed_fields,
    -- and the new version row is created only after the worker accepts (FR-037).
    proposed_version_id   uuid references public.agreement_versions(id) on delete set null,
    changed_fields        jsonb not null default '{}'::jsonb,
    explanation           text,
    review_status         text not null default 'pending'
                          check (review_status in ('pending', 'accepted', 'rejected')),
    created_at            timestamptz not null default now()
);

create table if not exists public.payments (
    id               uuid primary key default gen_random_uuid(),
    agreement_id     uuid not null references public.agreements(id) on delete cascade,
    expected_amount  numeric(12, 2) not null,
    received_amount  numeric(12, 2) not null default 0,
    payment_deadline date,
    payment_status   text not null default 'pending'
                     check (payment_status in ('pending', 'partially_paid', 'paid', 'overdue')),
    last_updated_at  timestamptz not null default now()
);

-- =====================================================================
-- Indexes
-- =====================================================================

create index if not exists idx_job_submissions_user_id        on public.job_submissions(user_id);
create index if not exists idx_agreements_user_id             on public.agreements(user_id);
create index if not exists idx_agreements_submission_id       on public.agreements(submission_id);
create index if not exists idx_agreement_versions_agreement_id on public.agreement_versions(agreement_id);
create index if not exists idx_confirmation_records_version_id on public.confirmation_records(agreement_version_id);
create index if not exists idx_risk_assessments_submission_id on public.risk_assessments(submission_id);
create index if not exists idx_agreement_changes_agreement_id on public.agreement_changes(agreement_id);
create index if not exists idx_agreement_changes_original_version_id on public.agreement_changes(original_version_id);
create index if not exists idx_agreement_changes_proposed_version_id on public.agreement_changes(proposed_version_id);
create index if not exists idx_payments_agreement_id          on public.payments(agreement_id);

-- =====================================================================
-- Lock enforcement: locked versions are immutable history
-- =====================================================================

-- UPDATE only: DELETE stays open so cascades from agreements/users still work.
create or replace function public.block_locked_version_update()
returns trigger
language plpgsql
as $$
begin
    if old.is_locked then
        raise exception 'agreement_versions row % is locked and cannot be updated', old.id
            using errcode = 'raise_exception';
    end if;
    return new;
end;
$$;

drop trigger if exists trg_agreement_versions_no_update_locked on public.agreement_versions;
create trigger trg_agreement_versions_no_update_locked
    before update on public.agreement_versions
    for each row execute function public.block_locked_version_update();

-- =====================================================================
-- updated_at maintenance
-- =====================================================================

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists trg_users_set_updated_at on public.users;
create trigger trg_users_set_updated_at
    before update on public.users
    for each row execute function public.set_updated_at();

drop trigger if exists trg_agreements_set_updated_at on public.agreements;
create trigger trg_agreements_set_updated_at
    before update on public.agreements
    for each row execute function public.set_updated_at();

-- =====================================================================
-- Auto-create the users row when an auth user signs up
-- =====================================================================

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
    insert into public.users (id, display_name, email)
    values (
        new.id,
        coalesce(
            new.raw_user_meta_data->>'display_name',
            nullif(split_part(new.email, '@', 1), ''),
            new.phone,
            'User'
        ),
        new.email
    )
    on conflict (id) do nothing;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_auth_user();

-- =====================================================================
-- Row Level Security
-- =====================================================================

alter table public.users               enable row level security;
alter table public.job_submissions     enable row level security;
alter table public.agreements          enable row level security;
alter table public.agreement_versions  enable row level security;
alter table public.confirmation_records enable row level security;
alter table public.risk_assessments    enable row level security;
alter table public.agreement_changes   enable row level security;
alter table public.payments            enable row level security;

-- users: own row only.
drop policy if exists "users_select_own" on public.users;
create policy "users_select_own" on public.users
    for select using (id = auth.uid());

drop policy if exists "users_update_own" on public.users;
create policy "users_update_own" on public.users
    for update using (id = auth.uid()) with check (id = auth.uid());

-- job_submissions: own submissions only.
drop policy if exists "job_submissions_all_own" on public.job_submissions;
create policy "job_submissions_all_own" on public.job_submissions
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());

-- agreements: own agreements only.
drop policy if exists "agreements_all_own" on public.agreements;
create policy "agreements_all_own" on public.agreements
    for all using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Child tables: reach rows only through an agreement owned by the caller.
drop policy if exists "agreement_versions_all_via_agreement" on public.agreement_versions;
create policy "agreement_versions_all_via_agreement" on public.agreement_versions
    for all using (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    );

drop policy if exists "confirmation_records_all_via_agreement" on public.confirmation_records;
create policy "confirmation_records_all_via_agreement" on public.confirmation_records
    for all using (
        exists (
            select 1
            from public.agreement_versions v
            join public.agreements a on a.id = v.agreement_id
            where v.id = agreement_version_id and a.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1
            from public.agreement_versions v
            join public.agreements a on a.id = v.agreement_id
            where v.id = agreement_version_id and a.user_id = auth.uid()
        )
    );

drop policy if exists "risk_assessments_all_via_submission" on public.risk_assessments;
create policy "risk_assessments_all_via_submission" on public.risk_assessments
    for all using (
        exists (
            select 1 from public.job_submissions s
            where s.id = submission_id and s.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1 from public.job_submissions s
            where s.id = submission_id and s.user_id = auth.uid()
        )
    );

drop policy if exists "agreement_changes_all_via_agreement" on public.agreement_changes;
create policy "agreement_changes_all_via_agreement" on public.agreement_changes
    for all using (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    );

drop policy if exists "payments_all_via_agreement" on public.payments;
create policy "payments_all_via_agreement" on public.payments
    for all using (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    ) with check (
        exists (
            select 1 from public.agreements a
            where a.id = agreement_id and a.user_id = auth.uid()
        )
    );

-- The backend uses the service_role key, which bypasses RLS entirely.
-- Public (unauthenticated) access — e.g. the confirm page — goes through
-- backend endpoints, never direct table access. No public policies exist.
