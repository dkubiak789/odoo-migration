{
    "name": "WS Migration Utilities",
    "summary": "Tools for repairing views and assisting database upgrades.",
    "description": """
WS Migration Utilities
======================

This module provides helper tools used during the migration to Odoo 19.
It includes logic for:

- scanning XML view definitions in the codebase,
- detecting orphaned or obsolete views stored in the database,
- safely removing invalid views,
- determining which modules must be reloaded,
- performing module-by-module updates,
- allowing repeated execution until all view issues are resolved.

The module is designed to be executed multiple times from the command line
(e.g. using -u ws_migration), especially during iterative migration steps.
""",
    "author": "WeSolved",
    "website": "https://wesolved.com",
    "license": "LGPL-3",
    "version": "19.0.1.0",
    "category": "Tools",
    "depends": [
        "base",
    ],
    "data": [
        # No views needed. Module works via Python logic and migration scripts.
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
    "post_init_hook": "post_init_hook",
}
