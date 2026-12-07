-- 002_profile_routing.sql — profile fields for legal routing scope.
-- Idempotent: safe to re-run in the Supabase SQL Editor.
--
-- Act 872 (Gig Workers Act 2025) covers platform work, or non-platform work
-- only in its Schedule; the Employment Act 1955 covers Peninsular Malaysia
-- and Labuan. These columns capture the routing inputs.

alter table public.users
    add column if not exists via_platform boolean;

alter table public.users
    add column if not exists service_category text;

alter table public.users
    add column if not exists work_region text check (work_region in ('peninsular_labuan', 'sabah', 'sarawak'));

comment on column public.users.via_platform is 'True when the worker finds work through a platform (in scope of Act 872).';
comment on column public.users.service_category is 'Act 872 Schedule category for non-platform work (acting, film_production, music, aesthetic, translation, journalism, prenatal_postnatal_care, elderly_palliative_rehab_care, photography_videography, other).';
comment on column public.users.work_region is 'Employment Act 1955 covers Peninsular Malaysia and Labuan only; Sabah and Sarawak route to general.';
