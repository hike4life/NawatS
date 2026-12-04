BEGIN;
CREATE OR REPLACE FUNCTION public.register_coffee_v2252(p_name text,p_profile jsonb,p_price numeric,p_cost numeric,p_stock integer,p_collection text) RETURNS bigint LANGUAGE plpgsql SET search_path=public AS $$
DECLARE pid bigint;
BEGIN
 IF nullif(btrim(p_name),'') IS NULL OR jsonb_typeof(p_profile) IS DISTINCT FROM 'array' OR jsonb_array_length(p_profile)<6 OR p_price IS NULL OR p_cost IS NULL OR p_stock IS NULL OR p_price<0 OR p_cost<0 OR p_stock<0 OR p_collection IS NULL OR p_collection NOT IN ('Artisan','Reserve') THEN RAISE EXCEPTION 'Invalid coffee registration'; END IF;
 LOCK TABLE public.coffee_catalog_v2, public.inventory IN SHARE ROW EXCLUSIVE MODE;
 IF EXISTS(SELECT 1 FROM public.coffee_catalog_v2 WHERE lower(btrim(name))=lower(btrim(p_name))) OR EXISTS(SELECT 1 FROM public.inventory WHERE lower(btrim(name))=lower(btrim(p_name))) THEN RAISE EXCEPTION 'Coffee already exists; use existing record'; END IF;
 INSERT INTO public.coffee_catalog_v2(name,profile) VALUES(btrim(p_name),p_profile);
 INSERT INTO public.inventory(name,category,default_price,landed_cost,stock,coffee_catalog_key,attributes) VALUES(btrim(p_name),'Coffee',p_price,p_cost,p_stock,btrim(p_name),jsonb_build_object('collection',p_collection)) RETURNING id INTO pid;
 RETURN pid;
END $$;
REVOKE ALL ON FUNCTION public.register_coffee_v2252(text,jsonb,numeric,numeric,integer,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.register_coffee_v2252(text,jsonb,numeric,numeric,integer,text) TO service_role;
COMMIT;
