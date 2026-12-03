BEGIN;
CREATE OR REPLACE FUNCTION coffee_complete_v221(p_id uuid,p_prices jsonb,p_payment text,p_shipping numeric,p_fees numeric) RETURNS void LANGUAGE plpgsql SET search_path=public AS $$
DECLARE o orders_v21%ROWTYPE; l jsonb; updated jsonb:='[]'; i integer:=0; price numeric;
BEGIN
 SELECT * INTO STRICT o FROM orders_v21 WHERE id=p_id FOR UPDATE;
 IF o.coffee_meta IS NULL THEN RAISE EXCEPTION 'Not a coffee order'; END IF;
 IF o.status='completed' THEN RETURN; END IF;
 IF o.status<>'pending' OR p_shipping IS NULL OR p_fees IS NULL OR p_shipping<0 OR p_fees<0 OR jsonb_array_length(p_prices)<>jsonb_array_length(o.lines) THEN RAISE EXCEPTION 'Invalid completion'; END IF;
 FOR l IN SELECT value FROM jsonb_array_elements(o.lines) LOOP
 price=(p_prices->>i)::numeric;
 IF price IS NULL OR price<0 THEN RAISE EXCEPTION 'Invalid price'; END IF;
 updated=updated||jsonb_build_array(l||jsonb_build_object('price',price)); i=i+1;
 END LOOP;
 UPDATE orders_v21 SET lines=updated,payment=p_payment,shipping=p_shipping,fees=p_fees,coffee_meta=coffee_meta||jsonb_build_object('original_lines',coalesce(coffee_meta->'original_lines',o.lines),'payment_status','Paid') WHERE id=p_id;
 PERFORM coffee_finish_v22(p_id,false);
END $$;
REVOKE ALL ON FUNCTION coffee_complete_v221(uuid,jsonb,text,numeric,numeric) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION coffee_complete_v221(uuid,jsonb,text,numeric,numeric) TO service_role;
COMMIT;
