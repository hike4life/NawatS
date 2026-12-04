BEGIN;
ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS coffee_catalog_key text;
COMMIT;
