"""
Responsibility:
- Validation policies for views:
- main implementation uses _check_xml()
- easy to plug an alternative for tests.
"""

class ViewValidator:
    """Abstraction for view validation."""

    def is_valid(self, view) -> bool:
        raise NotImplementedError


class OdooViewValidator(ViewValidator):
    """Default validator using Odoo's _check_xml()."""

    def is_valid(self, view) -> bool:
        view.ensure_one()
        try:
            view.with_context(lang=None)._check_xml()
            return True
        except Exception:
            return False
