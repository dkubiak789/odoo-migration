import os
import sys

from odoo import api, SUPERUSER_ID


def _get_run_view_cleanup():
    """Locate migrations/19.0.1.1/view_cleanup and return run_view_cleanup(env)."""
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Make that directory importable as a top-level package (view_cleanup)
    if base_dir not in sys.path:
        sys.path.append(base_dir)

    from view_cleanup.orchestration import run_view_cleanup
    return run_view_cleanup


def post_init_hook(env):
    """Run the view cleanup pipeline on initial installation.

    Odoo 19 calls this hook with a single `env` argument.
    """
    # If you ever need a fresh env, you can rebuild it, but here we can re-use `env`.
    run_view_cleanup = _get_run_view_cleanup()
    run_view_cleanup(env)
