-- =====================================================================
-- 1) Create orphan_views_csv and load data from CSV
-- =====================================================================

DROP TABLE IF EXISTS orphan_views_csv;

CREATE TEMP TABLE orphan_views_csv (
    module  text,
    view_id int,
    xml_id  text,
    model   text,
    name    text,
    active  boolean,
    status  text,
    notes   text
);

\copy orphan_views_csv FROM '/tmp/odoo_migration_reports/orphan_views_cleanup.csv' WITH (FORMAT csv, HEADER true);

-- quick sanity: total rows
SELECT COUNT(*) FROM orphan_views_csv;

-- =====================================================================
-- 2) DELETED_* views still present in ir_ui_view
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_deleted_still_in_ir_ui_view.csv

SELECT
    c.module,
    c.view_id,
    c.xml_id,
    c.model,
    c.name,
    c.active,
    c.status,
    c.notes,
    v.model  AS db_model,
    v.name   AS db_name,
    v.active AS db_active
FROM orphan_views_csv c
JOIN ir_ui_view v ON v.id = c.view_id
WHERE c.status LIKE 'DELETED%'
ORDER BY c.module, c.view_id;

\o

-- =====================================================================
-- 3) DELETED_* views that still have ir_model_data records
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_deleted_still_in_ir_model_data.csv

SELECT
    c.module,
    c.view_id,
    c.xml_id,
    c.status,
    imd.id     AS imd_id,
    imd.module AS imd_module,
    imd.name   AS imd_name,
    imd.res_id AS imd_res_id
FROM orphan_views_csv c
JOIN ir_model_data imd
      ON imd.module = c.module
     AND imd.name   = split_part(c.xml_id, '.', 2)
WHERE c.status LIKE 'DELETED%'
ORDER BY c.module, c.view_id;

\o

-- =====================================================================
-- 4) KEPT_* views missing from ir_ui_view
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_kept_missing_in_ir_ui_view.csv

SELECT
    c.*
FROM orphan_views_csv c
LEFT JOIN ir_ui_view v ON v.id = c.view_id
WHERE c.status LIKE 'KEPT%'
  AND v.id IS NULL
ORDER BY c.module, c.view_id;

\o

-- =====================================================================
-- 5) KEPT_* views with mismatched model / name / active
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_kept_field_mismatches.csv

SELECT
    c.module,
    c.view_id,
    c.xml_id,
    c.status,
    c.model  AS csv_model,
    v.model  AS db_model,
    c.name   AS csv_name,
    v.name   AS db_name,
    c.active AS csv_active,
    v.active AS db_active
FROM orphan_views_csv c
JOIN ir_ui_view v ON v.id = c.view_id
WHERE c.status LIKE 'KEPT%'
  AND (
        c.model  IS DISTINCT FROM v.model
     OR c.name   IS DISTINCT FROM v.name
     OR c.active IS DISTINCT FROM v.active
  )
ORDER BY c.module, c.view_id;

\o

-- =====================================================================
-- 6) KEPT_* views with missing or wrong ir_model_data XML IDs
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_kept_xmlid_inconsistencies.csv

SELECT
    c.module,
    c.view_id,
    c.xml_id,
    c.status,
    imd.id       AS imd_id,
    imd.module   AS imd_module,
    imd.name     AS imd_name,
    imd.res_id   AS imd_res_id,
    CASE
        WHEN imd.id IS NULL
            THEN 'MISSING_XMLID'
        WHEN imd.res_id <> c.view_id
            THEN 'RES_ID_MISMATCH'
        ELSE 'OK'
    END AS issue
FROM orphan_views_csv c
LEFT JOIN ir_model_data imd
       ON imd.module = c.module
      AND imd.name   = split_part(c.xml_id, '.', 2)
WHERE c.status LIKE 'KEPT%'
  AND (imd.id IS NULL OR imd.res_id <> c.view_id)
ORDER BY c.module, c.view_id;

\o

-- =====================================================================
-- 7) Overview summary
-- =====================================================================

\o /tmp/odoo_migration_reports/validations/orphan_views_validation_overview.txt

SELECT 'deleted_still_in_ir_ui_view'     AS check_name, COUNT(*) AS problem_count
FROM (
    SELECT 1
    FROM orphan_views_csv c
    JOIN ir_ui_view v ON v.id = c.view_id
    WHERE c.status LIKE 'DELETED%'
) s
UNION ALL
SELECT 'deleted_still_in_ir_model_data', COUNT(*)
FROM (
    SELECT 1
    FROM orphan_views_csv c
    JOIN ir_model_data imd
          ON imd.module = c.module
         AND imd.name   = split_part(c.xml_id, '.', 2)
    WHERE c.status LIKE 'DELETED%'
) s
UNION ALL
SELECT 'kept_missing_in_ir_ui_view', COUNT(*)
FROM (
    SELECT 1
    FROM orphan_views_csv c
    LEFT JOIN ir_ui_view v ON v.id = c.view_id
    WHERE c.status LIKE 'KEPT%'
      AND v.id IS NULL
) s
UNION ALL
SELECT 'kept_field_mismatches', COUNT(*)
FROM (
    SELECT 1
    FROM orphan_views_csv c
    JOIN ir_ui_view v ON v.id = c.view_id
    WHERE c.status LIKE 'KEPT%'
      AND (
            c.model  IS DISTINCT FROM v.model
         OR c.name   IS DISTINCT FROM v.name
         OR c.active IS DISTINCT FROM v.active
      )
) s
UNION ALL
SELECT 'kept_xmlid_inconsistencies', COUNT(*)
FROM (
    SELECT 1
    FROM orphan_views_csv c
    LEFT JOIN ir_model_data imd
           ON imd.module = c.module
          AND imd.name   = split_part(c.xml_id, '.', 2)
    WHERE c.status LIKE 'KEPT%'
      AND (imd.id IS NULL OR imd.res_id <> c.view_id)
) s
ORDER BY check_name;

\o