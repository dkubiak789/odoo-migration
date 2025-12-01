from .common import STUDIO_PREFIX


class ViewClassifier:
    """Classifies views into orphan / non-orphan, coded / non-coded."""

    def __init__(self, env):
        self.env = env
        self.Module = env["ir.module.module"]
        self._installed_states = {"installed", "to upgrade", "to install"}

    def compute_orphan_views(self, imd_data, code_xml_ids):
        """
        From ir.model.data rows and code XML IDs, return:
          - orphan_view_ids: set of view IDs considered orphan
          - view_info: dict[view_id] -> {module, name, xml_id}
        """
        orphan_view_ids = set()
        view_info = {}

        for imd in imd_data:
            module = imd["module"]
            name = imd["name"]
            view_id = imd["res_id"]

            xml_id = f"{module}.{name}" if module else name

            # Skip studio views
            if xml_id.startswith(STUDIO_PREFIX):
                continue

            # Skip if module is not installed/known
            if module:
                mod = self.Module.search([("name", "=", module)], limit=1)
                if not mod or mod.state not in self._installed_states:
                    continue

            if xml_id not in code_xml_ids and view_id:
                orphan_view_ids.add(view_id)
                view_info[view_id] = {
                    "module": module,
                    "name": name,
                    "xml_id": xml_id,
                }

        return orphan_view_ids, view_info

    def split_deletable_vs_parents(self, orphan_view_ids):
        """
        Split orphan IDs into deletable (no children) vs parents (have children).
        """
        if not orphan_view_ids:
            return set(), set()

        view_ids_list = list(orphan_view_ids)

        child_groups = self.env["ir.ui.view"].read_group(
            [("inherit_id", "in", view_ids_list)],
            ["inherit_id"],
            ["inherit_id"],
        )
        parents_with_children = {
            group["inherit_id"][0]
            for group in child_groups
            if group.get("inherit_id")
        }

        leaf_candidates = orphan_view_ids.difference(parents_with_children)
        kept_parent_ids = orphan_view_ids.intersection(parents_with_children)
        return leaf_candidates, kept_parent_ids

    def collect_coded_view_ids_by_module(self, imd_data, code_xml_ids):
        """
        Group view_ids by module for views whose XML id is present in code.
        """
        installed_states = self._installed_states
        Module = self.Module
        coded_views_by_module = {}

        for imd in imd_data:
            module = imd["module"]
            xml_id = imd["name"]
            view_id = imd["res_id"]
            if not view_id or not module:
                continue

            if xml_id.startswith(STUDIO_PREFIX):
                continue

            mod = Module.search([("name", "=", module)], limit=1)
            if not mod or mod.state not in installed_states:
                continue

            if xml_id not in code_xml_ids:
                continue

            coded_views_by_module.setdefault(module, set()).add(view_id)

        return coded_views_by_module
