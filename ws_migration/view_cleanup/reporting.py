import csv
from pathlib import Path
from .common import REPORT_CSV_PATH


def save_csv(path: str, rows: list[list[str]], header: list[str]) -> None:
    """Save rows (list of lists) to CSV file, creating directories if needed."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def save_csv_report(rows: list[list[str]]) -> None:
    """Wrapper to persist the view cleanup report to the default location."""
    header = [
        "module",
        "view_id",
        "xml_id",
        "model",
        "name",
        "active",
        "status",
        "notes",
    ]
    save_csv(REPORT_CSV_PATH, rows, header)
    print(f"Report saved to {REPORT_CSV_PATH}")


class ViewCleanupReportBuilder:
    """Builds CSV rows describing actions taken on views."""

    def build_rows(
        self,
        imd_data,
        view_info,
        view_data,
        orphan_view_ids,
        deleted_orphan_ids,
        deleted_invalid_with_code_ids,
        delete_errors,
        kept_parent_ids,
        kept_valid_orphans,
    ):
        rows = []
        for imd in imd_data:
            module = imd["module"] or ""
            local_name = imd["name"] or ""
            view_id = imd["res_id"]
            xml_id = f"{module}.{local_name}" if module else local_name

            vdata = view_data.get(view_id, {}) if view_id else {}
            model = vdata.get("model") or ""
            vname = vdata.get("name") or ""
            active = vdata.get("active")
            active_str = "" if active is None else str(bool(active))

            notes = ""
            if view_id in deleted_orphan_ids:
                status = "DELETED_ORPHAN_INVALID_LEAF"
                notes = "orphan, invalid, no children – deleted"
            elif view_id in deleted_invalid_with_code_ids:
                status = "DELETED_INVALID_WITH_CODE"
                notes = "invalid view with code XML id – deleted to be recreated on module update"
            elif view_id in delete_errors:
                status = "DELETE_ERROR"
                notes = delete_errors[view_id]
            elif view_id in kept_parent_ids:
                status = "KEPT_HAS_CHILDREN"
                notes = "orphan, but is parent of other views"
            elif view_id in kept_valid_orphans:
                status = "KEPT_ORPHAN_BUT_VALID"
                notes = "orphan by XML id, but _check_xml() passed"
            elif view_id in orphan_view_ids:
                status = "KEPT_ORPHAN_OTHER_REASON"
                notes = "orphan by XML id, not deleted (see logic)"
            else:
                status = "KEPT_NOT_ORPHAN"
                notes = "xml id present in code or skipped (studio/module state/etc.)"

            rows.append([
                module,
                str(view_id) if view_id else "",
                xml_id,
                model,
                vname,
                active_str,
                status,
                notes,
            ])

        rows.sort(key=lambda r: (r[0], int(r[1] or 0)))
        return rows
