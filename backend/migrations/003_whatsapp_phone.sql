-- 003_whatsapp_phone.sql — WhatsApp phone number on the users table.
-- Idempotent: safe to re-run in the Supabase SQL Editor.
--
-- Stored in normalised digits-only form (see services/phone.py: spaces,
-- dashes and a leading '+' stripped; a leading '0' becomes '60').

alter table public.users
    add column if not exists whatsapp_phone text;

create unique index if not exists users_whatsapp_phone_key
    on public.users (whatsapp_phone)
    where whatsapp_phone is not null;

comment on column public.users.whatsapp_phone is 'WhatsApp number in normalised digits-only form (e.g. 60123456789); unique when present.';
