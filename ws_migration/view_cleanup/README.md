# How to run the View Cleanup pipeline

## STEP 1 — Run the main post-migration cleanup script

**File:** `post-migration.py`

### ✔ What it does:

* scans addons for XML view IDs
* loads DB metadata (`ir_ui_view`, `ir_model_data`)
* detects orphan views (not in code)
* detects coded-but-invalid views
* deletes invalid views safely
* prepares module update list
* generates `orphan_views_cleanup.csv`

### ▶ How to run:
```bash
bin/start_odoo --stop-after-init -d yourdb -u your_migration_module
```
After this step, you get the main CSV report:
```
/tmp/odoo_migration_reports/orphan_views_cleanup.csv
```

---

## STEP 2 — Update all modules

This step recreates any deleted views that still exist in the code.

### ▶ How to run:

```bash
bin/start_odoo --stop-after-init --no-http -d yourdb -u all
```
(or use the exact module list printed by the script)

### ✔ What it does:

* Odoo rebuilds XML views from code
* All valid coded views are restored
* Broken/orphan views remain deleted

---

## STEP 3 — Run the validation SQL

**File:** `orphan_views_validate.sql`

This loads the `orphan_views_cleanup.csv` into a temporary helper table and generates validation reports under:
```
/tmp/odoo_migration_reports/validations/
```
### ▶ How to run (recommended)

Run both SQL scripts in the same `psql` session so the temp table survives:
```bash
psql -d yourdb
```
Inside the `psql` shell:
```sql
\i /path/to/orphan_views_validate.sql
\i /path/to/orphan_views_ir_model_data.sql
```
Make sure the CSV is present at:
```
/tmp/odoo_migration_reports/orphan_views_cleanup.csv
```

---

## STEP 4 — Fix leftover ir_model_data entries

**File:** `orphan_views_ir_model_data.sql`

This uses the same temporary table from Step 3 to remove `ir_model_data` rows pointing to deleted views.

> Note: This script must be run in the same `psql` session immediately after Step 3, as shown above.

---

## STEP 5 — (Optional) Deep verification with `verify_views.py`

**File:** `view_cleanup/verify_views.py`

This reuses `orphan_views_cleanup.csv` and the current database state to:

* check each row’s expectations (`status`, `notes`) against the actual `ir.ui.view` records,
* run `_check_xml()` via `OdooViewValidator.is_valid(view)` on existing views,
* write a timestamped verification CSV under:
  ```
  /tmp/odoo_migration_reports/validations/
  ```

### ▶ How to run (Odoo shell)

Start an Odoo shell on your database:
```bash
bin/python_odoo
```
Then in the Python shell:
```python
from pathlib import Path
import sys

# Make the migration folder importable
base = Path("/path/to/ws_migration/migrations/19.0.1.1")
sys.path.append(str(base))

from view_cleanup import verify_views

session.open()
env = session.env
verify_views.verify_views(env)
```
This generates a file like:
```
/tmp/odoo_migration_reports/validations/orphan_views_verification_YYYYMMDD_HHMMSS.csv
```
containing, for each CSV row:

* whether the view exists in DB,
* whether `_check_xml()` passes,
* CSV vs DB mismatches (model/name/active),
* high-level issues (e.g. “EXPECTED_DELETED_BUT_PRESENT”, “EXPECTED_KEPT_BUT_MISSING”).

---

## STEP 6 — (Optional) Run validation SQL again

Same as Step 3, but only run `orphan_views_validate.sql` to re-check the state after cleanup.

### ✔ What it confirms:

* no deleted views remain in DB
* no leftover XML-ID rows remain
* kept views are consistent

If the summary shows all zeros (except maybe 1 mismatch), cleanup is complete.

---

# Summary of the Full Flow

| Step | Script / Action                     | Purpose                                        |
| ---- | ----------------------------------- | ---------------------------------------------- |
| 1    | `post-migration.py`                 | Detect & delete invalid views, generate report |
| 2    | `-u all`                            | Recreate code-based views                      |
| 3    | `orphan_views_validate.sql`         | Validate DB after update                       |
| 4    | `orphan_views_ir_model_data.sql`    | Clean leftover XML-ID records                  |
| 5    | `view_cleanup/verify_views.py`      | Deep verify views vs CSV + `_check_xml()`      |
| 6    | (optional) `orphan_views_validate`  | Confirm DB is clean                            |
```
