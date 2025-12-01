/*
Purpose:
    Safely delete ir_model_data entries pointing to views that no longer exist.

Behavior:
    - Only affects records marked as deleted in orphan_views_csv (status LIKE 'DELETED%').
    - Matches XML-ID by module and name (module from c.module, name from c.xml_id without prefix).
    - Ensures the ir_model_data record refers to a view (ir.ui.view).
    - Ensures the referenced view record no longer exists in ir_ui_view.
    - Skips records with noupdate = TRUE (or not explicitly FALSE).
    - Skips all records belonging to studio/studio_customization modules.
    - Skips records with empty module (user custom views).

Usage:
    Run after populating the orphan_views_csv helper table.
    Review affected rows with a SELECT using the same WHERE conditions before executing.
*/

DELETE FROM ir_model_data imd
USING orphan_views_csv c
WHERE
    -- only records marked as DELETED_* in the CSV
    c.status LIKE 'DELETED%'

    -- exact XML-ID match (strip the module prefix from c.xml_id)
    AND imd.module = c.module
    AND imd.name   = regexp_replace(c.xml_id, '^[^.]+\.', '')

    -- must refer to a view, not menus/actions/models/etc.
    AND imd.model = 'ir.ui.view'

    -- the referenced view must no longer exist
    AND NOT EXISTS (
        SELECT 1 FROM ir_ui_view v WHERE v.id = imd.res_id
    )

    -- do not touch noupdate="1" records
    AND (imd.noupdate IS FALSE OR imd.noupdate IS NULL)

    -- exclude studio customizations (very important)
    AND imd.module NOT LIKE 'studio%'
    AND imd.module NOT LIKE 'studio_customization_%'

    -- do not touch user custom views stored under an empty module
    AND imd.module <> ''
;
