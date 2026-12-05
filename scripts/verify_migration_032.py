"""Read-only verification of the applied Urban Aanchol migration 032.

Run from the project root:
    python scripts/verify_migration_032.py

This script does not execute DDL, acquire migration locks, or modify data.
It verifies migration history, expected new columns, FK definitions and
approved exception-table boundaries.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.connection import get_database_connection  # noqa: E402


EXPECTED_DATABASE_NAME = "urban_aanchol"
EXPECTED_LATEST_MIGRATION = "032"

GROUP_A = {
    "products",
    "product_occasions",
    "product_styles",
    "product_moods",
    "product_tags",
    "media_assets",
    "product_media",
    "knowledge_documents",
    "knowledge_chunks",
    "knowledge_entities",
    "knowledge_entity_relations",
    "knowledge_document_entities",
    "knowledge_chunk_entities",
    "product_holds",
}

GROUP_B = {
    "customers",
    "orders",
    "order_items",
    "shipments",
    "shipment_items",
    "payments",
    "payment_allocations",
}

EXCEPTIONS = {
    "product_embeddings",
    "knowledge_chunk_embeddings",
    "order_idempotency",
}

NEW_TIMESTAMP_COLUMNS = {
    "product_occasions": {"created_at", "updated_at"},
    "product_styles": {"created_at", "updated_at"},
    "product_moods": {"created_at", "updated_at"},
    "product_tags": {"created_at", "updated_at"},
    "product_media": {"created_at", "updated_at"},
    "knowledge_chunks": {"updated_at"},
    "knowledge_entity_relations": {"updated_at"},
    "knowledge_document_entities": {"updated_at"},
    "knowledge_chunk_entities": {"created_at", "updated_at"},
}

ACTOR_COLUMNS = {
    "created_by": ("audit_actors", "actor_id"),
    "created_executed_by": ("app_users", "user_id"),
    "created_session_id": ("app_sessions", "session_id"),
    "updated_by": ("audit_actors", "actor_id"),
    "updated_executed_by": ("app_users", "user_id"),
    "updated_session_id": ("app_sessions", "session_id"),
}

ATTRIBUTE_COLUMNS = {f"attribute{i}" for i in range(1, 6)}
IN_SCOPE = GROUP_A | GROUP_B


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def verify_history(cur) -> None:
    cur.execute(
        """
        SELECT version, description
        FROM public.schema_migrations
        ORDER BY version;
        """
    )
    history = cur.fetchall()
    require(bool(history), "Migration history is empty.")

    versions = [row[0] for row in history]
    descriptions = dict(history)
    require(
        descriptions.get("032") == "add_audit_columns_to_existing_tables",
        "Migration 032 is missing or has an unexpected description.",
    )
    require(
        versions[-1] == EXPECTED_LATEST_MIGRATION,
        "Expected migration 032 to be the latest recorded migration; "
        f"found {versions[-1]!r}.",
    )
    print(
        "Migration history passed: migration 032 is recorded with the "
        "expected description and is the latest migration."
    )


def verify_columns(cur) -> None:
    expected = {}

    # Six new nullable BIGINT audit-reference columns on each of 21 tables.
    for table in IN_SCOPE:
        for column in ACTOR_COLUMNS:
            expected[(table, column)] = ("bigint", "YES", None, None)

    # Five new nullable VARCHAR(255) attributes on each of 14 Group A tables.
    for table in GROUP_A:
        for column in ATTRIBUTE_COLUMNS:
            expected[(table, column)] = ("character varying", "YES", 255, None)

    # Only the 15 timestamps newly introduced by migration 032.
    # Existing created_at/updated_at columns are deliberately not counted here.
    for table, columns in NEW_TIMESTAMP_COLUMNS.items():
        for column in columns:
            expected[(table, column)] = (
                "timestamp with time zone",
                "NO",
                None,
                "CURRENT_TIMESTAMP",
            )

    cur.execute(
        """
        SELECT
            table_name,
            column_name,
            data_type,
            is_nullable,
            character_maximum_length,
            column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = ANY(%s);
        """,
        (sorted(IN_SCOPE),),
    )

    actual = {
        (table, column): (data_type, nullable, char_length, default)
        for table, column, data_type, nullable, char_length, default
        in cur.fetchall()
    }

    errors = []
    for key, expected_value in expected.items():
        actual_value = actual.get(key)
        if actual_value is None:
            errors.append(f"Missing column {key[0]}.{key[1]}")
            continue

        exp_type, exp_nullable, exp_length, exp_default = expected_value
        act_type, act_nullable, act_length, act_default = actual_value

        if act_type != exp_type:
            errors.append(f"{key[0]}.{key[1]}: type {act_type}, expected {exp_type}")
        if act_nullable != exp_nullable:
            errors.append(
                f"{key[0]}.{key[1]}: nullable {act_nullable}, expected {exp_nullable}"
            )
        if act_length != exp_length:
            errors.append(
                f"{key[0]}.{key[1]}: length {act_length}, expected {exp_length}"
            )
        if exp_default == "CURRENT_TIMESTAMP":
            if not act_default or "CURRENT_TIMESTAMP" not in act_default.upper():
                errors.append(
                    f"{key[0]}.{key[1]}: default {act_default!r}, "
                    "expected CURRENT_TIMESTAMP"
                )

    require(not errors, "Column verification failed:\n- " + "\n- ".join(errors))

    expected_count = 126 + 70 + 15
    require(
        len(expected) == expected_count == 211,
        f"Internal expected-column count mismatch: {len(expected)}.",
    )
    print(
        "Column verification passed: 126 audit references, "
        "70 attributes, 15 new timestamps; all 211 expected additions present."
    )


def verify_foreign_keys(cur) -> None:
    expected = {}
    for table in IN_SCOPE:
        for column, (target_table, target_column) in ACTOR_COLUMNS.items():
            name = f"{table}_{column}_fkey"
            expected[name] = (table, column, target_table, target_column)

    cur.execute(
        """
        SELECT
            con.conname,
            src.relname,
            src_col.attname,
            tgt.relname,
            tgt_col.attname,
            con.confdeltype,
            con.confupdtype,
            con.convalidated,
            cardinality(con.conkey),
            cardinality(con.confkey)
        FROM pg_constraint AS con
        JOIN pg_class AS src ON src.oid = con.conrelid
        JOIN pg_namespace AS src_ns ON src_ns.oid = src.relnamespace
        JOIN pg_class AS tgt ON tgt.oid = con.confrelid
        JOIN pg_namespace AS tgt_ns ON tgt_ns.oid = tgt.relnamespace
        JOIN pg_attribute AS src_col
          ON src_col.attrelid = con.conrelid
         AND src_col.attnum = con.conkey[1]
        JOIN pg_attribute AS tgt_col
          ON tgt_col.attrelid = con.confrelid
         AND tgt_col.attnum = con.confkey[1]
        WHERE src_ns.nspname = 'public'
          AND tgt_ns.nspname = 'public'
          AND con.contype = 'f'
          AND con.conname = ANY(%s);
        """,
        (sorted(expected),),
    )

    actual = {row[0]: row[1:] for row in cur.fetchall()}
    errors = []

    for name, expected_values in expected.items():
        row = actual.get(name)
        if row is None:
            errors.append(f"Missing FK {name}")
            continue

        (
            source_table,
            source_column,
            target_table,
            target_column,
            delete_code,
            update_code,
            is_validated,
            source_count,
            target_count,
        ) = row

        if (source_table, source_column, target_table, target_column) != expected_values:
            errors.append(f"{name}: FK target/source mismatch")
        if delete_code != "r":
            errors.append(f"{name}: delete action is not RESTRICT")
        if update_code != "a":
            errors.append(f"{name}: update action is not NO ACTION")
        if not is_validated:
            errors.append(f"{name}: constraint is not validated")
        if source_count != 1 or target_count != 1:
            errors.append(f"{name}: expected a single-column FK")

    require(not errors, "FK verification failed:\n- " + "\n- ".join(errors))
    require(len(actual) == 126, f"Expected 126 FKs, found {len(actual)}.")
    print(
        "Foreign-key verification passed: all 126 FKs have the expected "
        "targets, ON DELETE RESTRICT, ON UPDATE NO ACTION, and validated status."
    )


def verify_exceptions(cur) -> None:
    exception_audit_columns = set(ACTOR_COLUMNS) | ATTRIBUTE_COLUMNS

    cur.execute(
        """
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = ANY(%s);
        """,
        (sorted(EXCEPTIONS),),
    )
    existing = {(table, column) for table, column in cur.fetchall()}

    unexpected = []
    for table in EXCEPTIONS:
        for column in exception_audit_columns:
            if (table, column) in existing:
                unexpected.append(f"{table}.{column}")

    require(
        not unexpected,
        "Unexpected migration-032 audit columns found on exception tables: "
        + ", ".join(sorted(unexpected)),
    )
    print(
        "Exception boundary passed: all three approved exception tables "
        "remain outside the new audit-column scope."
    )


def main() -> int:
    with get_database_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_schema();")
            database_name, schema_name = cur.fetchone()
            print(f"Connected database: {database_name}")
            print(f"Current schema: {schema_name}")
            require(
                database_name == EXPECTED_DATABASE_NAME,
                f"Unexpected database: {database_name!r}",
            )
            require(schema_name == "public", f"Unexpected schema: {schema_name!r}")

            verify_history(cur)
            verify_columns(cur)
            verify_foreign_keys(cur)
            verify_exceptions(cur)

    print("\nMIGRATION 032 LIVE SCHEMA VERIFICATION PASSED.")
    print("Read-only verification completed; no database changes were made.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
