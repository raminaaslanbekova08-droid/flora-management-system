CREATE ROLE flora_admin WITH LOGIN PASSWORD 'admin_secure_pass_2024';
CREATE ROLE flora_app WITH LOGIN PASSWORD 'app_secure_pass_2024';
CREATE ROLE flora_readonly WITH LOGIN PASSWORD 'readonly_secure_pass_2024';


GRANT ALL PRIVILEGES ON DATABASE flora_db TO flora_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO flora_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO flora_admin;

GRANT CONNECT ON DATABASE flora_db TO flora_app;
GRANT USAGE ON SCHEMA public TO flora_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO flora_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO flora_app;

GRANT CONNECT ON DATABASE flora_db TO flora_readonly;
GRANT USAGE ON SCHEMA public TO flora_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO flora_readonly;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE OR REPLACE VIEW v_product_catalog AS
SELECT 
    p.product_id,
    p.name,
    p.category,
    p.supplier,
    p.composition,
    p.base_price,
    p.image_path,
    COALESCE(SUM(s.quantity), 0) AS total_stock,
    CASE 
        WHEN COALESCE(SUM(s.quantity), 0) <= 3 THEN TRUE 
        ELSE FALSE 
    END AS low_stock,

    CASE 
        WHEN NOT EXISTS (
            SELECT 1 FROM order_items oi
            JOIN orders o ON oi.order_id = o.order_id
            JOIN variants v ON oi.variant_id = v.variant_id
            WHERE v.product_id = p.product_id
            AND o.order_date >= DATE_TRUNC('month', CURRENT_DATE - INTERVAL '1 month')
            AND o.order_date < DATE_TRUNC('month', CURRENT_DATE)
        ) THEN 0.75  -- скидка 25%
        ELSE 1.00
    END AS discount_multiplier
FROM products p
LEFT JOIN variants v ON p.product_id = v.product_id
LEFT JOIN stock_items s ON v.variant_id = s.variant_id
GROUP BY p.product_id, p.name, p.category, p.supplier, p.composition, p.base_price, p.image_path;

CREATE OR REPLACE FUNCTION fn_audit_trigger() RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'DELETE') THEN
        INSERT INTO audit_log (table_name, record_id, action, performed_by, details)
        VALUES (TG_TABLE_NAME, OLD.order_id, 'DELETE', current_user, row_to_json(OLD)::text);
        RETURN OLD;
    ELSIF (TG_OP = 'UPDATE') THEN
        INSERT INTO audit_log (table_name, record_id, action, performed_by, details)
        VALUES (TG_TABLE_NAME, NEW.order_id, 'UPDATE', current_user, row_to_json(NEW)::text);
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        INSERT INTO audit_log (table_name, record_id, action, performed_by, details)
        VALUES (TG_TABLE_NAME, NEW.order_id, 'INSERT', current_user, row_to_json(NEW)::text);
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_orders_audit
AFTER INSERT OR UPDATE OR DELETE ON orders
FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();

CREATE OR REPLACE FUNCTION fn_audit_stock_trigger() RETURNS TRIGGER AS $$
BEGIN
    IF (TG_OP = 'UPDATE') THEN
        INSERT INTO audit_log (table_name, record_id, action, performed_by, details)
        VALUES ('stock_items', NEW.stock_id, 'UPDATE', current_user, 
                'old_qty=' || OLD.quantity || ', new_qty=' || NEW.quantity);
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_stock_audit
AFTER UPDATE ON stock_items
FOR EACH ROW EXECUTE FUNCTION fn_audit_stock_trigger();