import os
import sys

from odoo import api, SUPERUSER_ID

# Ensure this directory is on sys.path so we can import view_cleanup.*
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if _CURRENT_DIR not in sys.path:
    sys.path.append(_CURRENT_DIR)

from view_cleanup.orchestration import run_view_cleanup


def migrate(cr, version):
    """Odoo migration hook: run view cleanup on module upgrade."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    run_view_cleanup(env)
