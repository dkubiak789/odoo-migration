You can get the deleted views by comparing the backup table with the current `ir_ui_view` on `view_id`.

Basic list:

```sql
SELECT
    b.view_id,
    b.xml_id,
    b.module,
    b.model,
    b.name,
    b.active,
    b.type,
    b.priority,
    b.create_date,
    b.write_date
FROM ir_ui_view_backup_before_cleanup AS b
LEFT JOIN ir_ui_view AS v
       ON v.id = b.view_id
WHERE v.id IS NULL
AND b.module LIKE 'ws_%'
ORDER BY b.module, b.view_id;
```


Just the count of deleted views:

```sql
SELECT COUNT(*) AS deleted_count
FROM ir_ui_view_backup_before_cleanup AS b
LEFT JOIN ir_ui_view AS v
       ON v.id = b.view_id
WHERE v.id IS NULL;
```


If you also want to see which ones have an XML ID and which don’t:

```sql
SELECT
    b.module,
    b.xml_id,
    b.view_id,
    b.model,
    b.name,
    (b.xml_id IS NOT NULL) AS has_xml_id
FROM ir_ui_view_backup_before_cleanup AS b
LEFT JOIN ir_ui_view AS v
       ON v.id = b.view_id
WHERE v.id IS NULL
ORDER BY has_xml_id DESC, b.module, b.view_id;
```
