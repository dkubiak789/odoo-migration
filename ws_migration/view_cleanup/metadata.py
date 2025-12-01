"""
Responsibility:
Encapsulate Odoo ORM queries related to view metadata.
"""

class ViewMetadataRepository:
    """Loads and provides metadata for views and their XML IDs."""

    def __init__(self, env):
        self.env = env

    def load_imd_for_views(self):
        """Return list of dicts for all ir.model.data entries pointing to ir.ui.view."""
        return self.env["ir.model.data"].search_read(
            [("model", "=", "ir.ui.view")],
            ["module", "name", "res_id"],
        )

    def load_view_data(self, view_ids):
        """Return dict[view_id] -> {'name': ..., 'model': ..., 'active': ...}."""
        View = self.env["ir.ui.view"]
        if not view_ids:
            return {}
        data = View.browse(list(view_ids)).read(["name", "model", "active"])
        return {rec["id"]: rec for rec in data}
