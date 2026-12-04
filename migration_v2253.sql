BEGIN;
ALTER TABLE public.green_coffee_v21 ADD COLUMN IF NOT EXISTS coffee_product_id bigint REFERENCES public.inventory(id);
COMMIT;
