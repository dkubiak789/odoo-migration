#!/usr/bin/env python3

"""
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

"""

import csv
import os
from datetime import datetime

from odoo import api, SUPERUSER_ID

from .validation import OdooViewValidator

CSV_PATH = "/tmp/odoo_migration_reports/orphan_views_cleanup.csv"
OUT_DIR = "/tmp/odoo_migration_reports/validations"


def _now_tag():
    # e.g. 20241201_153045
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def _resolve_view(env, View, xml_id, view_id):
    """
    Try to resolve a view record, preferring xml_id and falling back to view_id.

    Returns an ir.ui.view recordset of size 0 or 1.
    """
    xml_id = (xml_id or "").strip()
    view = View.browse()

    # 1) Prefer XML ID – stable across deletes/recreates
    if xml_id:
        try:
            view = env.ref(xml_id)
        except ValueError:
            view = View.browse()

    # 2) Fallback to numeric ID if nothing found and we have an ID
    if (not view or not view.exists()) and view_id:
        candidate = View.browse(view_id)
        if candidate and candidate.exists():
            view = candidate[0]
        else:
            view = View.browse()

    return view


def verify_views(env):
    """
    1) Check views in DB vs orphan_views_cleanup.csv (status/notes expectations)
    2) Run OdooViewValidator.is_valid(view) for existing views
    3) Write timestamped CSV with results
    """
    if not os.path.exists(CSV_PATH):
        raise RuntimeError(f"CSV not found: {CSV_PATH}")

    os.makedirs(OUT_DIR, exist_ok=True)
    tag = _now_tag()
    out_path = os.path.join(OUT_DIR, f"orphan_views_verification_{tag}.csv")

    View = env["ir.ui.view"].with_context(active_test=False)
    validator = OdooViewValidator()

    rows = []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Normalize / parse basic fields
            view_id = int(row["view_id"]) if row.get("view_id") else None
            status = row.get("status") or ""
            notes = row.get("notes") or ""
            module = row.get("module") or ""
            xml_id = row.get("xml_id") or ""
            csv_model = row.get("model") or ""
            csv_name = row.get("name") or ""
            csv_active = (row.get("active") or "").strip().lower() == "true"

            in_db = False
            db_model = ""
            db_name = ""
            db_active = ""
            xml_valid = ""
            issues = []

            # Use helper to resolve the view by xml_id first, then by view_id
            view = _resolve_view(env, View, xml_id, view_id)

            if view and view.exists():
                view = view[0]
                in_db = True
                db_model = view.model or ""
                db_name = view.name or ""
                db_active = bool(view.active)

                # 2) structural XML validity via OdooViewValidator
                xml_valid = validator.is_valid(view)

                # Compare CSV vs DB fields (like the SQL validation does)
                if csv_model and csv_model != db_model:
                    issues.append("MODEL_MISMATCH")
                if csv_name and csv_name != db_name:
                    issues.append("NAME_MISMATCH")
                if csv_active != db_active:
                    issues.append("ACTIVE_MISMATCH")
            else:
                in_db = False

            # 1) Check expectations from status/notes
            # NOTE: adjust these rules if you need finer categories.
            if status.startswith("DELETED"):
                # Expect view to be gone
                if in_db:
                    issues.append("EXPECTED_DELETED_BUT_PRESENT")
            elif status.startswith("KEPT"):
                # Expect view to still exist
                if not in_db:
                    issues.append("EXPECTED_KEPT_BUT_MISSING")

            # Optional: sanity check for comments in notes
            if "invalid" in notes.lower() and in_db and xml_valid is True:
                issues.append("NOTES_SAY_INVALID_BUT_XML_VALID")
            if "passed" in notes.lower() and in_db and xml_valid is False:
                issues.append("NOTES_SAY_VALID_BUT_XML_INVALID")

            rows.append({
                "module": module,
                "view_id": view_id,
                "xml_id": xml_id,
                "csv_model": csv_model,
                "db_model": db_model,
                "csv_name": csv_name,
                "db_name": db_name,
                "csv_active": csv_active,
                "db_active": db_active,
                "status": status,
                "notes": notes,
                "in_db": in_db,
                "xml_valid": xml_valid,
                "issues": ";".join(issues) if issues else "",
            })

    fieldnames = [
        "module",
        "view_id",
        "xml_id",
        "csv_model",
        "db_model",
        "csv_name",
        "db_name",
        "csv_active",
        "db_active",
        "status",
        "notes",
        "in_db",
        "xml_valid",
        "issues",
    ]

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

    env.cr.commit()
    print(f"[verify_views] Wrote verification CSV: {out_path}")


def main(cr, registry):
    env = api.Environment(cr, SUPERUSER_ID, {})
    verify_views(env)
