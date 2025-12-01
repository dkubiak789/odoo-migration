from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Set, Tuple, Iterable, Optional, List

from odoo import api, models  # type: ignore

from .validation import ViewValidator
from .classification import ViewClassifier
from .common import MODULES_TO_UPDATE, STUDIO_PREFIX


# -------------------------------------------------------------------------
# Result object for deletion passes
# -------------------------------------------------------------------------

@dataclass
class DeletionResult:
    """
    Aggregated result of deleting a batch of views.
    """
    deleted_ids: Set[int] = field(default_factory=set)
    errors: Dict[int, str] = field(default_factory=dict)
    kept_parent_ids: Set[int] = field(default_factory=set)
    kept_valid_ids: Set[int] = field(default_factory=set)


# -------------------------------------------------------------------------
# Main service
# -------------------------------------------------------------------------

class ViewDeletionService:
    """
    Provides high-level operations for deleting invalid or orphaned views.

    Design goals:
    - Business logic (which views to delete) is kept in public methods.
    - Core unlink logic is centralized in _delete_view_batch().
    - Safe rollback via savepoints per module.
    - Supports multiple use-cases:
        1) orphan views not present in code
        2) coded views present in XML but corrupted in DB
        3) views belonging to uninstalled / removed modules
    """

    def __init__(self, env: api.Environment, validator: ViewValidator) -> None:
        self.env = env
        self.validator = validator
        self.View: models.Model = env["ir.ui.view"]

    # ------------------------------------------------------------------
    # PUBLIC API
    # ------------------------------------------------------------------

    def delete_invalid_orphans(
        self,
        orphan_view_ids: Set[int],
        view_info: Dict[int, Dict[str, Optional[str]]],
    ) -> Tuple[Set[int], Dict[int, str], Set[int], Set[int]]:
        """
        Delete invalid orphan *leaf* views.
        Orphan = XML ID not present in code.

        Steps:
        - Split orphan views into leafs (no children) and parents (must not delete)
        - Only leafs are passed to deletion logic
        - Return sets for reporting

        Returns:
            (
                deleted_ids,
                errors,
                kept_parent_ids,
                kept_valid_orphans,
            )
        """
        classifier = ViewClassifier(self.env)
        leaf_ids, parent_ids = classifier.split_deletable_vs_parents(orphan_view_ids)

        # Nothing to delete
        if not leaf_ids:
            return set(), {}, parent_ids, set()

        # Group leaf views by module (each module executed in its own savepoint)
        views_by_module = self._group_by_module(leaf_ids, view_info)

        # Execute batch deletion
        result = self._delete_view_batch(views_by_module)

        # Orphan parents detected before deletion
        result.kept_parent_ids |= parent_ids

        return (
            result.deleted_ids,
            result.errors,
            result.kept_parent_ids,
            result.kept_valid_ids,
        )

    def delete_invalid_coded_views(
        self,
        coded_views_by_module: Dict[str, Set[int]],
        already_deleted_ids: Set[int],
    ) -> Tuple[Set[int], Dict[int, str]]:
        """
        Delete invalid views whose XML ID still exists in code.

        Only deletes:
        - views not already removed as orphans
        - views failing _check_xml()
        - views without children

        Returns:
            deleted_ids, errors
        """
        # Remove views already deleted in orphan pass
        views_by_module = {
            module: (ids - already_deleted_ids)
            for module, ids in coded_views_by_module.items()
            if ids - already_deleted_ids
        }

        result = self._delete_view_batch(views_by_module)
        return result.deleted_ids, result.errors

    def delete_views_from_uninstalled_modules(
        self,
        imd_data: List[Dict[str, object]],
        view_info: Dict[int, Dict[str, Optional[str]]],
    ) -> Tuple[Set[int], Dict[int, str], Set[int]]:
        """
        Delete views belonging to uninstalled / removed modules.

        Strategy:
        - Use ir.model.data rows (imd_data) to find views whose 'module' is not in an
          installed/to-upgrade/to-install state.
        - Skip Studio views.
        - Only delete leaf views (no children via inherit_id), keep parents.
        - Do NOT add their modules to MODULES_TO_UPDATE, since those modules are gone.

        Returns:
            deleted_ids, errors, kept_parent_ids
        """
        Module = self.env["ir.module.module"]
        classifier = ViewClassifier(self.env)
        installed_states = classifier._installed_states

        removed_module_view_ids: Set[int] = set()

        for imd in imd_data:
            module = imd.get("module")
            view_id = imd.get("res_id")
            name = imd.get("name")

            if not module or not view_id or not name:
                continue

            # ir_model_data loader guarantees strings here
            module_str = str(module)
            xml_name = str(name)
            vid = int(view_id)

            xml_id = f"{module_str}.{xml_name}"
            if xml_id.startswith(STUDIO_PREFIX):
                continue

            mod = Module.search([("name", "=", module_str)], limit=1)
            if mod and mod.state in installed_states:
                # Installed/known module → not handled here
                continue

            removed_module_view_ids.add(vid)

            # Ensure we have minimal info for reporting
            if vid not in view_info:
                view_info[vid] = {
                    "module": module_str,
                    "name": xml_name,
                    "xml_id": xml_id,
                }

        if not removed_module_view_ids:
            return set(), {}, set()

        # Split into leaf vs parents (do NOT delete parents)
        leaf_ids, parent_ids = classifier.split_deletable_vs_parents(
            removed_module_view_ids
        )

        errors: Dict[int, str] = {}
        deleted_ids: Set[int] = set()
        View = self.View.with_context(active_test=False)

        for vid in leaf_ids:
            view = View.browse(vid)
            if not view or not view.exists():
                continue
            try:
                view.unlink()
                deleted_ids.add(vid)
            except Exception as exc:  # pragma: no cover - defensive
                errors[vid] = f"UNINSTALLED_MODULE_DELETE_FAILED: {exc!r}"

        return deleted_ids, errors, parent_ids

    # ------------------------------------------------------------------
    # INTERNAL HELPERS
    # ------------------------------------------------------------------

    def _group_by_module(
        self,
        view_ids: Iterable[int],
        view_info: Dict[int, Dict[str, Optional[str]]],
    ) -> Dict[str, Set[int]]:
        """
        Group view IDs by their module for savepoint batching.
        Unknown module → empty string (safe fallback).
        """
        grouped: Dict[str, Set[int]] = {}
        for vid in view_ids:
            module = view_info.get(vid, {}).get("module") or ""
            grouped.setdefault(module, set()).add(vid)
        return grouped

    # ------------------------------------------------------------------
    # CORE LOGIC (shared by both public deletion pathways)
    # ------------------------------------------------------------------

    def _delete_view_batch(
        self,
        views_by_module: Dict[str, Set[int]],
    ) -> DeletionResult:
        """
        Core deletion logic shared by both delete_invalid_orphans() and
        delete_invalid_coded_views().

        Performs:
        - per-module savepoint
        - validity check via validator.is_valid()
        - protection from deleting parents (inherit_id)
        - unlink attempts
        - rollback on any module-level error
        - tracking deleted views and errors
        """
        result = DeletionResult()

        for module, ids in views_by_module.items():
            with self.env.cr.savepoint() as sp:
                locally_deleted: Set[int] = set()

                for view in self.View.browse(list(ids)):
                    # View may have been deleted by a previous pass
                    if not view.exists():
                        continue

                    # Skip structurally valid views (keep them)
                    if self.validator.is_valid(view):
                        result.kept_valid_ids.add(view.id)
                        continue

                    # Avoid deleting parents (defensive against FK failures)
                    has_children = self.View.with_context(active_test=False).search_count(
                        [("inherit_id", "=", view.id)]
                    ) > 0
                    if has_children:
                        result.kept_parent_ids.add(view.id)
                        continue

                    # Try to delete
                    try:
                        view.unlink()
                        locally_deleted.add(view.id)

                    except Exception as e:
                        # Roll back module-level savepoint
                        sp.rollback()

                        # Record errors for all previously deleted IDs in this module
                        for dvid in locally_deleted:
                            result.errors[dvid] = (
                                "Deletion rolled back due to error in same module"
                            )

                        result.errors[view.id] = repr(e)
                        locally_deleted.clear()
                        break

                # Register successful deletes
                for vid in locally_deleted:
                    result.deleted_ids.add(vid)
                    if module:
                        MODULES_TO_UPDATE.add(module)

        return result
