BEGIN;
-- New orders use roast-to-order; old reserved-stock orders retain their original lifecycle.
CREATE OR REPLACE FUNCTION coffee_create_bulk_v2255(p_id uuid,p_lines jsonb,p_customer text,p_phone text,p_address text,p_payment text,p_notes text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE l jsonb; p inventory%ROWTYPE; saved jsonb='[]'; oz numeric; q integer; g integer;
BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended(p_id::text,22));
 IF EXISTS(SELECT 1 FROM orders_v21 WHERE id=p_id) THEN RETURN; END IF;
 IF jsonb_array_length(p_lines)=0 THEN RAISE EXCEPTION 'Empty order'; END IF;
 FOR l IN SELECT value FROM jsonb_array_elements(p_lines) LOOP
 SELECT * INTO STRICT p FROM inventory WHERE id=(l->>'product_id')::bigint;
 IF lower(trim(p.category)) NOT IN ('coffee','coffee beans','roasted coffee','roasted coffee beans') OR p.attributes->>'availability'='sold_out' THEN RAISE EXCEPTION 'Coffee unavailable'; END IF;
 oz=coalesce((l->>'package_oz')::numeric,12); q=(l->>'quantity')::integer; g=coalesce((l->>'green_g')::integer,401);
 IF oz<=0 OR q<=0 OR g<=0 OR (l->>'price')::numeric IS NULL OR (l->>'price')::numeric<0 THEN RAISE EXCEPTION 'Invalid package'; END IF;
 saved=saved||jsonb_build_array(l||jsonb_build_object('package_oz',oz,'green_g',g,'cost',round(coalesce(p.landed_cost,0)*oz/12,4)));
 END LOOP;
 INSERT INTO orders_v21(id,lines,customer,phone,address,channel,payment,shipping,fees,status,coffee_meta) VALUES(p_id,saved,p_customer,p_phone,p_address,'Direct',p_payment,0,0,'pending',jsonb_build_object('bulk_v2255',true,'allocations','[]'::jsonb,'payment_status','Unpaid','notes',p_notes));
END $$;
CREATE OR REPLACE FUNCTION coffee_consume_bulk_v2255(p_product bigint,p_grams integer,p_order uuid) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE lot green_coffee_v21%ROWTYPE; left_g integer=p_grams; take_g integer; mode text;
BEGIN
 IF p_grams<=0 THEN RAISE EXCEPTION 'Invalid green weight'; END IF;
 SELECT coalesce(attributes->>'availability','manual') INTO STRICT mode FROM inventory WHERE id=p_product FOR UPDATE;
 IF mode='tracked' THEN
 FOR lot IN SELECT * FROM green_coffee_v21 WHERE coffee_product_id=p_product AND grams>0 ORDER BY id FOR UPDATE LOOP
 take_g=least(left_g,lot.grams); UPDATE green_coffee_v21 SET grams=grams-take_g WHERE id=lot.id; left_g=left_g-take_g; EXIT WHEN left_g=0;
 END LOOP;
 IF left_g>0 THEN RAISE EXCEPTION 'Insufficient tracked green coffee'; END IF;
 END IF;
 INSERT INTO activity_v21(action,details) VALUES('bulk green consumption',jsonb_build_object('product',p_product,'order',p_order,'grams',p_grams,'mode',mode));
END $$;
CREATE OR REPLACE FUNCTION coffee_prepare_bulk_v2255(p_order uuid,p_line integer,p_batch uuid,p_qty integer,p_profile jsonb,p_fulfillment text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE; l jsonb;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_order FOR UPDATE;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(o.coffee_meta->'allocations') a WHERE a->>'batch'=p_batch::text AND (a->>'line')::integer=p_line) THEN RETURN; END IF;
 l=o.lines->p_line;
 PERFORM coffee_prepare_v2254(p_order,p_line,p_batch,p_qty,p_profile,p_fulfillment);
 IF o.coffee_meta->>'bulk_v2255'='true' THEN PERFORM coffee_consume_bulk_v2255((l->>'product_id')::bigint,coalesce((p_profile->>'green_consumed_g')::integer,(l->>'green_g')::integer*p_qty),p_order); END IF;
END $$;
CREATE OR REPLACE FUNCTION coffee_complete_bulk_v2255(p_id uuid,p_prices jsonb,p_payment text,p_shipping numeric,p_fees numeric) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE; l jsonb; i integer=0; prepared integer; remaining integer;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_id FOR UPDATE;
 IF o.status='completed' THEN RETURN; END IF;
 IF o.status<>'pending' OR o.coffee_meta IS NULL THEN RAISE EXCEPTION 'Not a pending coffee order'; END IF;
 IF o.coffee_meta->>'bulk_v2255'='true' THEN
 FOR l IN SELECT value FROM jsonb_array_elements(o.lines) LOOP
 SELECT coalesce(sum((a->>'qty')::integer),0) INTO prepared FROM jsonb_array_elements(o.coffee_meta->'allocations') a WHERE (a->>'line')::integer=i;
 remaining=(l->>'quantity')::integer-prepared;
 IF remaining>0 THEN PERFORM coffee_consume_bulk_v2255((l->>'product_id')::bigint,remaining*(l->>'green_g')::integer,p_id); END IF;
 i=i+1;
 END LOOP;
 END IF;
 PERFORM coffee_complete_v225(p_id,p_prices,p_payment,p_shipping,p_fees);
END $$;
CREATE OR REPLACE FUNCTION coffee_cancel_bulk_v2255(p_id uuid,p_cancel boolean) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_id FOR UPDATE;
 IF NOT p_cancel OR o.status<>'pending' OR o.coffee_meta IS NULL THEN RAISE EXCEPTION 'Invalid cancellation'; END IF;
 IF o.coffee_meta->>'bulk_v2255'='true' THEN
 IF jsonb_array_length(o.coffee_meta->'allocations')>0 THEN RAISE EXCEPTION 'Prepared coffee requires manual reconciliation before cancellation'; END IF;
 UPDATE orders_v21 SET status='canceled' WHERE id=p_id;
 ELSE PERFORM coffee_finish_v22(p_id,true); END IF;
END $$;
CREATE OR REPLACE FUNCTION coffee_adjust_green_v2255(p_id uuid,p_grams integer,p_reason text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE old_g integer;
BEGIN
 IF p_grams<0 OR nullif(trim(p_reason),'') IS NULL THEN RAISE EXCEPTION 'Invalid adjustment'; END IF;
 SELECT grams INTO STRICT old_g FROM green_coffee_v21 WHERE id=p_id FOR UPDATE;
 UPDATE green_coffee_v21 SET grams=p_grams WHERE id=p_id;
 INSERT INTO activity_v21(action,details) VALUES('green adjustment',jsonb_build_object('lot',p_id,'before',old_g,'after',p_grams,'reason',p_reason));
END $$;
REVOKE ALL ON FUNCTION coffee_create_bulk_v2255(uuid,jsonb,text,text,text,text,text),coffee_consume_bulk_v2255(bigint,integer,uuid),coffee_prepare_bulk_v2255(uuid,integer,uuid,integer,jsonb,text),coffee_complete_bulk_v2255(uuid,jsonb,text,numeric,numeric),coffee_cancel_bulk_v2255(uuid,boolean),coffee_adjust_green_v2255(uuid,integer,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION coffee_create_bulk_v2255(uuid,jsonb,text,text,text,text,text),coffee_consume_bulk_v2255(bigint,integer,uuid),coffee_prepare_bulk_v2255(uuid,integer,uuid,integer,jsonb,text),coffee_complete_bulk_v2255(uuid,jsonb,text,numeric,numeric),coffee_cancel_bulk_v2255(uuid,boolean),coffee_adjust_green_v2255(uuid,integer,text) TO service_role;
COMMIT;
NOTIFY pgrst, 'reload schema';
