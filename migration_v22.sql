BEGIN;
-- Additive metadata on existing orders; existing backup tables remain sufficient.
ALTER TABLE orders_v21 ADD COLUMN IF NOT EXISTS coffee_meta jsonb;
CREATE OR REPLACE FUNCTION coffee_prepare_v22(p_order uuid,p_line integer,p_batch uuid,p_qty integer,p_profile jsonb) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE; m jsonb; a jsonb; prepared integer; target integer;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_order FOR UPDATE;
 IF o.coffee_meta IS NULL OR o.status<>'pending' THEN RAISE EXCEPTION 'Not an open coffee order'; END IF;
 m=o.coffee_meta; a=coalesce(m->'allocations','[]'::jsonb);
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(a) x WHERE x->>'batch'=p_batch::text AND (x->>'line')::integer=p_line) THEN RETURN; END IF;
 target=(o.lines->p_line->>'quantity')::integer;
 SELECT coalesce(sum((x->>'qty')::integer),0) INTO prepared FROM jsonb_array_elements(a) x WHERE (x->>'line')::integer=p_line;
 IF target IS NULL OR p_qty<=0 OR prepared+p_qty>target THEN RAISE EXCEPTION 'Invalid preparation quantity'; END IF;
 INSERT INTO roast_batches_v2(id,profile) VALUES(p_batch,p_profile) ON CONFLICT(id) DO NOTHING;
 IF NOT EXISTS(SELECT 1 FROM roast_batches_v2 WHERE id=p_batch AND profile=p_profile) THEN RAISE EXCEPTION 'Batch profile mismatch'; END IF;
 UPDATE orders_v21 SET coffee_meta=jsonb_set(m,'{allocations}',a||jsonb_build_array(jsonb_build_object('batch',p_batch,'line',p_line,'qty',p_qty))) WHERE id=p_order;
END $$;
CREATE OR REPLACE FUNCTION coffee_create_v22(p_id uuid,p_lines jsonb,p_customer text,p_phone text,p_address text,p_payment text,p_notes text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended(p_id::text,22));
 IF EXISTS(SELECT 1 FROM orders_v21 WHERE id=p_id) THEN RETURN; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_lines) x WHERE NOT EXISTS(SELECT 1 FROM inventory i WHERE i.id=(x->>'product_id')::bigint AND lower(trim(i.category)) IN ('coffee','coffee beans','roasted coffee','roasted coffee beans'))) THEN RAISE EXCEPTION 'Coffee products only'; END IF;
 PERFORM checkout_v21(p_id,p_lines,p_customer,p_phone,p_address,'Direct',p_payment,0,0,'pending');
 UPDATE orders_v21 SET coffee_meta=jsonb_build_object('allocations','[]'::jsonb,'payment_status','Unpaid','notes',p_notes) WHERE id=p_id;
END $$;
CREATE OR REPLACE FUNCTION coffee_finish_v22(p_id uuid,p_cancel boolean) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_id FOR UPDATE;
 IF o.coffee_meta IS NULL THEN RAISE EXCEPTION 'Not a coffee order'; END IF;
 IF NOT p_cancel AND EXISTS(SELECT 1 FROM jsonb_array_elements(o.lines) WITH ORDINALITY l(x,n) WHERE (x->>'quantity')::integer <> (SELECT coalesce(sum((a->>'qty')::integer),0) FROM jsonb_array_elements(o.coffee_meta->'allocations') a WHERE (a->>'line')::integer=n-1)) THEN RAISE EXCEPTION 'Preparation incomplete'; END IF;
 PERFORM finish_order_v21(p_id,p_cancel);
END $$;
REVOKE ALL ON FUNCTION coffee_prepare_v22(uuid,integer,uuid,integer,jsonb),coffee_create_v22(uuid,jsonb,text,text,text,text,text),coffee_finish_v22(uuid,boolean) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION coffee_prepare_v22(uuid,integer,uuid,integer,jsonb),coffee_create_v22(uuid,jsonb,text,text,text,text,text),coffee_finish_v22(uuid,boolean) TO service_role;
CREATE OR REPLACE FUNCTION coffee_create_prepared_v22(p_id uuid,p_lines jsonb,p_customer text,p_phone text,p_address text,p_payment text,p_batch uuid,p_qty integer,p_profile jsonb) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
BEGIN
 PERFORM coffee_create_v22(p_id,p_lines,p_customer,p_phone,p_address,p_payment,'');
 PERFORM coffee_prepare_v22(p_id,0,p_batch,p_qty,p_profile);
END $$;
CREATE OR REPLACE FUNCTION coffee_payment_v22(p_id uuid,p_status text) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
BEGIN
 IF p_status NOT IN ('Unpaid','Paid','Refunded') THEN RAISE EXCEPTION 'Invalid payment status'; END IF;
 UPDATE orders_v21 SET coffee_meta=jsonb_set(coffee_meta,'{payment_status}',to_jsonb(p_status)) WHERE id=p_id AND coffee_meta IS NOT NULL;
 IF NOT FOUND THEN RAISE EXCEPTION 'Order not found'; END IF;
END $$;
REVOKE ALL ON FUNCTION coffee_create_prepared_v22(uuid,jsonb,text,text,text,text,uuid,integer,jsonb),coffee_payment_v22(uuid,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION coffee_create_prepared_v22(uuid,jsonb,text,text,text,text,uuid,integer,jsonb),coffee_payment_v22(uuid,text) TO service_role;
COMMIT;
