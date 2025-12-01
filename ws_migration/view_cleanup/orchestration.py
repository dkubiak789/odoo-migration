# view_cleanup/orchestration.py
from odoo import api, SUPERUSER_ID
from odoo.tools import config

from .scanning import XmlIdScanner
from .metadata import ViewMetadataRepository
from .classification import ViewClassifier
from .validation import OdooViewValidator
from .deletion import ViewDeletionService
from .reporting import ViewCleanupReportBuilder, save_csv_report
from .common import MODULES_TO_UPDATE
from .view_backup import backup_ir_ui_view


def run_view_cleanup(env):
    """Main orchestration for the view cleanup pipeline.

    Can be called from:
    - post-migration script
    - post_init_hook / pre_init_hook
    """
    # 0) Backup all views before any deletion
    backup_ir_ui_view(env)

    # Infrastructure
    scanner = XmlIdScanner(fs_reader=None)
    repo = ViewMetadataRepository(env)
    classifier = ViewClassifier(env)
    validator = OdooViewValidator()
    deleter = ViewDeletionService(env, validator)
    reporter = ViewCleanupReportBuilder()

    addons_paths = config["addons_path"]
    code_xml_ids = scanner.scan_xml_ids(addons_paths)

    imd_data = repo.load_imd_for_views()
    all_view_ids = {imd["res_id"] for imd in imd_data if imd["res_id"]}
    view_data = repo.load_view_data(all_view_ids)

    # 1) Orphan analysis
    orphan_view_ids, view_info = classifier.compute_orphan_views(
        imd_data, code_xml_ids
    )

    # 2) Delete invalid orphan leaf views
    (
        deleted_orphan_ids,
        delete_errors,
        kept_parent_ids,
        kept_valid_orphans,
    ) = deleter.delete_invalid_orphans(orphan_view_ids, view_info)

    # 2b) Delete views from uninstalled / removed modules
    (
        deleted_uninstalled_ids,
        uninstalled_errors,
        uninstalled_parents,
    ) = deleter.delete_views_from_uninstalled_modules(imd_data, view_info)
    deleted_orphan_ids.update(deleted_uninstalled_ids)
    delete_errors.update(uninstalled_errors)
    kept_parent_ids.update(uninstalled_parents)

    # Modules of orphan views are candidates for update
    for vid in orphan_view_ids:
        info = view_info.get(vid)
        if info and info.get("module"):
            MODULES_TO_UPDATE.add(info["module"])

    # 3) Delete invalid views that still have code
    coded_views_by_module = classifier.collect_coded_view_ids_by_module(
        imd_data, code_xml_ids
    )
    deleted_invalid_with_code_ids, extra_errors = deleter.delete_invalid_coded_views(
        coded_views_by_module, already_deleted_ids=deleted_orphan_ids
    )
    delete_errors.update(extra_errors)

    # 4) Persist modules_to_update
    if MODULES_TO_UPDATE:
        env["ir.config_parameter"].sudo().set_param(
            "migration.modules_to_update",
            ",".join(sorted(MODULES_TO_UPDATE)),
        )
        print(
            "Modules to update:\nbin/start_odoo --stop-after-init --no-http -u "
            f"{','.join(sorted(MODULES_TO_UPDATE))}"
        )

    # 5) Reporting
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
    rows = reporter.build_rows(
        imd_data=imd_data,
        view_info=view_info,
        view_data=view_data,
        orphan_view_ids=orphan_view_ids,
        deleted_orphan_ids=deleted_orphan_ids,
        deleted_invalid_with_code_ids=deleted_invalid_with_code_ids,
        delete_errors=delete_errors,
        kept_parent_ids=kept_parent_ids,
        kept_valid_orphans=kept_valid_orphans,
    )

    save_csv_report(rows)
    print("View cleanup pipeline finished.")
