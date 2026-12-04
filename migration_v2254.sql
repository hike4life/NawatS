BEGIN;
CREATE OR REPLACE FUNCTION public.coffee_prepare_v2254(p_order uuid,p_line integer,p_batch uuid,p_qty integer,p_profile jsonb,p_fulfillment text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
BEGIN
 IF p_fulfillment IS NULL OR p_fulfillment NOT IN ('Pickup','Delivery','Shipping') THEN RAISE EXCEPTION 'Invalid fulfillment method'; END IF;
 PERFORM coffee_prepare_v22(p_order,p_line,p_batch,p_qty,p_profile);
 UPDATE orders_v21 SET coffee_meta=coffee_meta||jsonb_build_object('fulfillment',p_fulfillment) WHERE id=p_order;
END $$;
REVOKE ALL ON FUNCTION public.coffee_prepare_v2254(uuid,integer,uuid,integer,jsonb,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.coffee_prepare_v2254(uuid,integer,uuid,integer,jsonb,text) TO service_role;
CREATE OR REPLACE FUNCTION public.coffee_catalog_edit_v2254(p_name text,p_profile jsonb,p_product bigint,p_price numeric,p_cost numeric,p_collection text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
BEGIN
 IF nullif(btrim(p_name),'') IS NULL OR jsonb_typeof(p_profile) IS DISTINCT FROM 'array' OR jsonb_array_length(p_profile)<5 THEN RAISE EXCEPTION 'Invalid profile'; END IF;
 IF p_product IS NOT NULL THEN
  IF p_price IS NULL OR p_cost IS NULL OR p_price<0 OR p_cost<0 OR p_collection IS NULL OR p_collection NOT IN ('Artisan','Reserve') THEN RAISE EXCEPTION 'Invalid pricing or collection'; END IF;
  UPDATE inventory SET default_price=p_price,landed_cost=p_cost,coffee_catalog_key=p_name,attributes=coalesce(attributes,'{}'::jsonb)||jsonb_build_object('collection',p_collection) WHERE id=p_product AND lower(trim(category)) IN ('coffee','coffee beans','roasted coffee','roasted coffee beans') AND (coffee_catalog_key=p_name OR (coffee_catalog_key IS NULL AND lower(trim(name))=lower(trim(p_name))));
  IF NOT FOUND THEN RAISE EXCEPTION 'Coffee link changed; reload catalog'; END IF;
 END IF;
 INSERT INTO coffee_catalog_v2(name,profile) VALUES(p_name,p_profile) ON CONFLICT(name) DO UPDATE SET profile=excluded.profile;
END $$;
REVOKE ALL ON FUNCTION public.coffee_catalog_edit_v2254(text,jsonb,bigint,numeric,numeric,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.coffee_catalog_edit_v2254(text,jsonb,bigint,numeric,numeric,text) TO service_role;
COMMIT;
