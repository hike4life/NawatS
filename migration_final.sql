BEGIN;
CREATE TABLE IF NOT EXISTS bundle_templates_v21(id uuid PRIMARY KEY, name text NOT NULL UNIQUE, components jsonb NOT NULL, portafilter_ids jsonb NOT NULL DEFAULT '[]', price numeric NOT NULL CHECK(price>=0));
ALTER TABLE bundle_templates_v21 ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON bundle_templates_v21 FROM PUBLIC,anon,authenticated;
GRANT SELECT,INSERT,UPDATE,DELETE ON bundle_templates_v21 TO service_role;
ALTER TABLE customers_v21 ADD COLUMN IF NOT EXISTS address text;
CREATE OR REPLACE FUNCTION register_customer_final(n text, ph text, addr text, coffee boolean) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE k uuid; matches integer; norm text;
BEGIN
 coffee=coalesce(coffee,false); n=trim(coalesce(n,'')); IF n='' THEN RETURN; END IF;
 norm=regexp_replace(coalesce(ph,''),'[^0-9]','','g');
 PERFORM pg_advisory_xact_lock(hashtextextended(lower(n),42));
 SELECT count(*) INTO matches FROM customers_v21 WHERE lower(trim(name))=lower(n) AND (regexp_replace(coalesce(phone,''),'[^0-9]','','g')=norm OR norm='' OR coalesce(phone,'')='');
 IF matches>1 THEN RETURN; END IF;
 SELECT id INTO k FROM customers_v21 WHERE lower(trim(name))=lower(n) AND (regexp_replace(coalesce(phone,''),'[^0-9]','','g')=norm OR norm='' OR coalesce(phone,'')='') LIMIT 1;
 IF k IS NULL THEN INSERT INTO customers_v21(id,name,phone,address,general,roastery) VALUES(gen_random_uuid(),n,ph,addr,NOT coffee,coffee);
 ELSE UPDATE customers_v21 SET roastery=coalesce(roastery,false) OR coffee,general=NOT(coalesce(roastery,false) OR coffee),phone=coalesce(nullif(ph,''),phone),address=coalesce(nullif(addr,''),address) WHERE id=k; END IF;
END $$;
CREATE OR REPLACE FUNCTION customer_sale_final() RETURNS trigger LANGUAGE plpgsql SET search_path=public AS $$
BEGIN PERFORM register_customer_final(NEW.customer_name,NEW.customer_phone,NEW.customer_address,EXISTS(SELECT 1 FROM inventory WHERE id=NEW.product_id AND lower(trim(category)) IN ('coffee','coffee beans','roasted coffee','roasted coffee beans'))); RETURN NEW; END $$;
DROP TRIGGER IF EXISTS customer_sale_final ON sales;
CREATE TRIGGER customer_sale_final AFTER INSERT OR UPDATE ON sales FOR EACH ROW EXECUTE FUNCTION customer_sale_final();
DO $$ DECLARE r record; BEGIN FOR r IN SELECT s.*,i.category FROM sales s LEFT JOIN inventory i ON i.id=s.product_id ORDER BY s.id LOOP PERFORM register_customer_final(r.customer_name,r.customer_phone,r.customer_address,coalesce(lower(trim(r.category)) IN ('coffee','coffee beans','roasted coffee','roasted coffee beans'),false)); END LOOP; END $$;
CREATE OR REPLACE FUNCTION assemble_bundle_final(p_name text,p_sku text,p_price numeric,p_qty integer,p_components jsonb) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE r record; c numeric; total numeric=0; target bigint;
BEGIN
 IF p_qty<=0 OR p_price<0 OR trim(p_name)='' OR jsonb_array_length(p_components)=0 THEN RAISE EXCEPTION 'Invalid assembly'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_name,43));
 SELECT id INTO target FROM inventory WHERE name=p_name;
 IF target IS NOT NULL AND NOT EXISTS(SELECT 1 FROM inventory WHERE id=target AND category='Fixed Bundle') THEN RAISE EXCEPTION 'Name belongs to another product'; END IF;
 FOR r IN SELECT (x->>'product_id')::bigint AS pid,sum((x->>'quantity')::integer)::integer AS qty FROM jsonb_array_elements(p_components) x GROUP BY 1 ORDER BY 1 LOOP
 IF r.qty<=0 OR r.pid=target THEN RAISE EXCEPTION 'Invalid component'; END IF;
 UPDATE inventory SET stock=stock-r.qty*p_qty WHERE id=r.pid AND stock>=r.qty*p_qty RETURNING coalesce(landed_cost,0) INTO c;
 IF NOT FOUND THEN RAISE EXCEPTION 'Insufficient component stock'; END IF; total=total+c*r.qty;
 END LOOP;
 INSERT INTO inventory(name,sku,category,stock,landed_cost,default_price) VALUES(p_name,p_sku,'Fixed Bundle',p_qty,total,p_price) ON CONFLICT(name) DO UPDATE SET landed_cost=(inventory.stock*inventory.landed_cost+p_qty*total)/(inventory.stock+p_qty),stock=inventory.stock+p_qty,default_price=p_price;
 INSERT INTO activity_v21(action,details) VALUES('bundle assembled',jsonb_build_object('name',p_name,'quantity',p_qty,'components',p_components));
END $$;
REVOKE ALL ON FUNCTION register_customer_final(text,text,text,boolean),customer_sale_final(),assemble_bundle_final(text,text,numeric,integer,jsonb) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION register_customer_final(text,text,text,boolean),customer_sale_final(),assemble_bundle_final(text,text,numeric,integer,jsonb) TO service_role;
COMMIT;

BEGIN;
CREATE OR REPLACE FUNCTION public.backup_full_final() RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path=public AS $$
DECLARE t text; rows jsonb; result jsonb='{}';
BEGIN
 FOREACH t IN ARRAY ARRAY['inventory','orders_v21','sales','customers_v21','purchase_orders_v21','supplier_mapping_v21','green_coffee_v21','coffee_catalog_v2','roast_batches_v2','activity_v21','sale_archive_rc1','bundle_templates_v21'] LOOP
 EXECUTE format('SELECT coalesce(jsonb_agg(to_jsonb(r) ORDER BY to_jsonb(r)::text),''[]''::jsonb) FROM public.%I r',t) INTO rows;
 result=result||jsonb_build_object(t,rows);
 END LOOP;
 RETURN jsonb_build_object('format','NawatCORE-full-v1','tables',result);
END $$;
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
 FOR i IN REVERSE cardinality(tables)..1 LOOP EXECUTE format('DELETE FROM public.%I',tables[i]); END LOOP;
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
