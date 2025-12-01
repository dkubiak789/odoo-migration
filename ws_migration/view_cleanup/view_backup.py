def backup_ir_ui_view(env):
    """Create a backup copy of ir_ui_view including view_id and xml_id.

    The backup is stored in a dedicated table so we can later verify that
    deleted views were properly re-created (or investigate missing ones).
    """
    cr = env.cr
    backup_table = "ir_ui_view_backup_before_cleanup"

    # Create the backup table if it doesn't exist yet
    cr.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {backup_table} (
            id              SERIAL PRIMARY KEY,
            view_id         INTEGER NOT NULL,
            xml_id          VARCHAR,
            module          VARCHAR,
            name            VARCHAR,
            model           VARCHAR,
            arch_db         TEXT,
            active          BOOLEAN,
            inherit_id      INTEGER,
            mode            VARCHAR,
            key             VARCHAR,
            type            VARCHAR,
            priority        INTEGER,
            create_date     TIMESTAMP WITHOUT TIME ZONE,
            write_date      TIMESTAMP WITHOUT TIME ZONE
        )
        """
    )

    # Avoid duplicating data if the migration is accidentally run twice
    cr.execute(f"SELECT 1 FROM {backup_table} LIMIT 1")
    if cr.fetchone():
        # Backup already exists; don't insert again
        return

    # Fill the backup table with a snapshot of all views + their xml_id (if any)
    cr.execute(
        f"""
        INSERT INTO {backup_table} (
            view_id,
            xml_id,
            module,
            name,
            model,
            arch_db,
            active,
            inherit_id,
            mode,
            key,
            type,
            priority,
            create_date,
            write_date
        )
        SELECT
            v.id                                                AS view_id,
            (imd.module || '.' || imd.name)                     AS xml_id,
            imd.module                                          AS module,
            v.name                                              AS name,
            v.model                                             AS model,
            v.arch_db                                           AS arch_db,
            v.active                                            AS active,
            v.inherit_id                                        AS inherit_id,
            v.mode                                              AS mode,
            v.key                                               AS key,
            v.type                                              AS type,
            v.priority                                          AS priority,
            v.create_date                                       AS create_date,
            v.write_date                                       AS write_date
        FROM ir_ui_view v
        LEFT JOIN ir_model_data imd
            ON imd.model = 'ir.ui.view'
           AND imd.res_id = v.id
        """
    )
    print(f"Backed up ir_ui_view records into {backup_table}.")
