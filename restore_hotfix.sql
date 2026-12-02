BEGIN;
CREATE OR REPLACE FUNCTION public.restore_full_final(p_data jsonb,p_replace boolean,p_expected jsonb) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
DECLARE tables text[]=ARRAY['inventory','orders_v21','sales','customers_v21','purchase_orders_v21','supplier_mapping_v21','green_coffee_v21','coffee_catalog_v2','roast_batches_v2','activity_v21','sale_archive_rc1','bundle_templates_v21']; t text; i integer; seq text; maxid bigint; r jsonb; exists_exact boolean;
BEGIN
 IF p_data->>'format' IS DISTINCT FROM 'NawatCORE-full-v1' OR jsonb_typeof(p_data->'tables') IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'Invalid backup format'; END IF;
 IF (SELECT count(*) FROM jsonb_object_keys(p_data->'tables'))<>cardinality(tables) THEN RAISE EXCEPTION 'Unexpected tables'; END IF;
 FOREACH t IN ARRAY tables LOOP
 IF jsonb_typeof(p_data->'tables'->t) IS DISTINCT FROM 'array' THEN RAISE EXCEPTION 'Missing table %',t; END IF;
 EXECUTE format('LOCK TABLE public.%I IN ACCESS EXCLUSIVE MODE',t);
 END LOOP;
 IF public.backup_full_final() IS DISTINCT FROM p_expected THEN RAISE EXCEPTION 'Database changed since safety backup; prepare again'; END IF;
 ALTER TABLE public.sales DISABLE TRIGGER customer_sale_final;
 IF p_replace THEN
 FOR i IN REVERSE cardinality(tables)..1 LOOP EXECUTE format('DELETE FROM public.%I WHERE true',tables[i]); END LOOP;
 END IF;
 FOREACH t IN ARRAY tables LOOP
 FOR r IN SELECT value FROM jsonb_array_elements(p_data->'tables'->t) LOOP
 IF jsonb_typeof(r)<>'object' THEN RAISE EXCEPTION 'Invalid row'; END IF;
 IF NOT p_replace THEN
 EXECUTE format('SELECT EXISTS(SELECT 1 FROM public.%I x WHERE to_jsonb(x)=$1)',t) INTO exists_exact USING r;
 IF exists_exact THEN CONTINUE; END IF;
 END IF;
 EXECUTE format('INSERT INTO public.%I OVERRIDING SYSTEM VALUE SELECT (jsonb_populate_record(NULL::public.%I,$1)).*',t,t) USING r;
 END LOOP;
 END LOOP;
 ALTER TABLE public.sales ENABLE TRIGGER customer_sale_final;
 FOREACH t IN ARRAY ARRAY['inventory','sales','activity_v21','sale_archive_rc1'] LOOP
 seq=pg_get_serial_sequence('public.'||t,'id');
 IF seq IS NOT NULL THEN EXECUTE format('SELECT coalesce(max(id),0) FROM public.%I',t) INTO maxid; PERFORM setval(seq::regclass,greatest(maxid,1),maxid>0); END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION public.backup_full_final(),public.restore_full_final(jsonb,boolean,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.backup_full_final(),public.restore_full_final(jsonb,boolean,jsonb) TO service_role;
COMMIT;
