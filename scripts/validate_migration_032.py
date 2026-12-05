"""Safely validate migration 032 inside a transaction, then roll it back.

Run from the project root:
    python scripts/validate_migration_032.py

This script deliberately never commits. It acquires the same transaction-scoped
advisory lock as scripts/run_migrations.py, executes migration 032, validates
the resulting schema, and explicitly rolls back all DDL before exiting.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.database.connection import get_database_connection  # noqa: E402


EXPECTED_DATABASE_NAME = "urban_aanchol"
MIGRATION_VERSION = "032"
EXPECTED_PREVIOUS_VERSION = "031"
EXPECTED_PREVIOUS_DESCRIPTION = "create_identity_audit_tables"
ADVISORY_LOCK_ID = 180018
MIGRATION_PATH = (
    PROJECT_ROOT
    / "database"
    / "schema"
    / "032_add_audit_columns_to_existing_tables.sql"
)

GROUP_A_TIMESTAMPS = {
    "products": set(),
    "product_occasions": {"created_at", "updated_at"},
    "product_styles": {"created_at", "updated_at"},
    "product_moods": {"created_at", "updated_at"},
    "product_tags": {"created_at", "updated_at"},
    "media_assets": set(),
    "product_media": {"created_at", "updated_at"},
    "knowledge_documents": set(),
    "knowledge_chunks": {"updated_at"},
    "knowledge_entities": set(),
    "knowledge_entity_relations": {"updated_at"},
    "knowledge_document_entities": {"updated_at"},
    "knowledge_chunk_entities": {"created_at", "updated_at"},
    "product_holds": set(),
}

GROUP_B_TABLES = {
    "customers",
    "orders",
    "order_items",
    "shipments",
    "shipment_items",
    "payments",
    "payment_allocations",
}

EXCEPTION_TABLES = {
    "product_embeddings",
    "knowledge_chunk_embeddings",
    "order_idempotency",
}

ACTOR_COLUMNS = {
    "created_by": ("bigint", None),
    "created_executed_by": ("bigint", None),
    "created_session_id": ("bigint", None),
    "updated_by": ("bigint", None),
    "updated_executed_by": ("bigint", None),
    "updated_session_id": ("bigint", None),
}

ATTRIBUTE_COLUMNS = {
    f"attribute{i}": ("character varying", 255) for i in range(1, 6)
}

FK_TARGETS = {
    "created_by": ("audit_actors", "actor_id"),
    "created_executed_by": ("app_users", "user_id"),
    "created_session_id": ("app_sessions", "session_id"),
    "updated_by": ("audit_actors", "actor_id"),
    "updated_executed_by": ("app_users", "user_id"),
    "updated_session_id": ("app_sessions", "session_id"),
}

IN_SCOPE_TABLES = set(GROUP_A_TIMESTAMPS) | GROUP_B_TABLES


def fetch_exception_signature(cur, table_name: str) -> tuple:
    """Capture columns, constraints and indexes for an exception table."""
    cur.execute(
        """
        SELECT
            column_name,
            data_type,
            is_nullable,
            character_maximum_length,
            column_default,
            datetime_precision,
            numeric_precision,
            udt_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = %s
        ORDER BY ordinal_position;
        """,
        (table_name,),
    )
    columns = tuple(cur.fetchall())

    cur.execute(
        """
        SELECT
            con.conname,
            con.contype,
            pg_get_constraintdef(con.oid)
        FROM pg_constraint AS con
        JOIN pg_class AS rel ON rel.oid = con.conrelid
        JOIN pg_namespace AS ns ON ns.oid = rel.relnamespace
        WHERE ns.nspname = 'public'
          AND rel.relname = %s
        ORDER BY con.conname;
        """,
        (table_name,),
    )
    constraints = tuple(cur.fetchall())

    cur.execute(
        """
        SELECT indexname, indexdef
        FROM pg_indexes
        WHERE schemaname = 'public'
          AND tablename = %s
        ORDER BY indexname;
        """,
        (table_name,),
    )
    indexes = tuple(cur.fetchall())
    return columns, constraints, indexes


def validate_migration_history(cur) -> None:
    cur.execute(
        """
        SELECT to_regclass('public.schema_migrations');
        """
    )
    if cur.fetchone()[0] is None:
        raise RuntimeError("public.schema_migrations does not exist.")

    cur.execute(
        """
        SELECT version, description
        FROM public.schema_migrations
        WHERE version IN (%s, %s)
        ORDER BY version;
        """,
        (EXPECTED_PREVIOUS_VERSION, MIGRATION_VERSION),
    )
    history = {version: description for version, description in cur.fetchall()}

    if history.get(EXPECTED_PREVIOUS_VERSION) != EXPECTED_PREVIOUS_DESCRIPTION:
        raise RuntimeError(
            "Migration 031 is not recorded with the expected description. "
            f"Found: {history.get(EXPECTED_PREVIOUS_VERSION)!r}"
        )
    if MIGRATION_VERSION in history:
        raise RuntimeError(
            "Migration 032 is already recorded. This validation script "
            "expects migration 032 to be pending."
        )


def validate_columns(cur) -> int:
    expected = {}

    for table_name, timestamps in GROUP_A_TIMESTAMPS.items():
        for column_name, (data_type, _) in ACTOR_COLUMNS.items():
            expected[(table_name, column_name)] = (
                data_type,
                "YES",
                None,
                None,
            )
        for column_name, (data_type, length) in ATTRIBUTE_COLUMNS.items():
            expected[(table_name, column_name)] = (
                data_type,
                "YES",
                length,
                None,
            )
        for column_name in timestamps:
            expected[(table_name, column_name)] = (
                "timestamp with time zone",
                "NO",
                None,
                "CURRENT_TIMESTAMP",
            )

    for table_name in GROUP_B_TABLES:
        for column_name, (data_type, _) in ACTOR_COLUMNS.items():
            expected[(table_name, column_name)] = (
                data_type,
                "YES",
                None,
                None,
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
        (sorted(IN_SCOPE_TABLES),),
    )
    actual_rows = cur.fetchall()
    actual = {
        (table_name, column_name): (
            data_type,
            is_nullable,
            char_length,
            column_default,
        )
        for (
            table_name,
            column_name,
            data_type,
            is_nullable,
            char_length,
            column_default,
        ) in actual_rows
    }

    errors = []
    for key, (expected_type, expected_nullable, expected_length, expected_default) in expected.items():
        actual_value = actual.get(key)
        if actual_value is None:
            errors.append(f"Missing column: {key[0]}.{key[1]}")
            continue

        actual_type, actual_nullable, actual_length, actual_default = actual_value
        if actual_type != expected_type:
            errors.append(
                f"{key[0]}.{key[1]}: expected type {expected_type}, got {actual_type}"
            )
        if actual_nullable != expected_nullable:
            errors.append(
                f"{key[0]}.{key[1]}: expected nullable={expected_nullable}, "
                f"got {actual_nullable}"
            )
        if actual_length != expected_length:
            errors.append(
                f"{key[0]}.{key[1]}: expected length {expected_length}, "
                f"got {actual_length}"
            )
        if expected_default == "CURRENT_TIMESTAMP":
            if not actual_default or "CURRENT_TIMESTAMP" not in actual_default.upper():
                errors.append(
                    f"{key[0]}.{key[1]}: expected CURRENT_TIMESTAMP default, "
                    f"got {actual_default!r}"
                )

    if errors:
        raise RuntimeError("Column validation failed:\n- " + "\n- ".join(errors))

    expected_count = len(expected)
    if expected_count != 211:
        raise RuntimeError(
            f"Internal validation expectation is wrong: expected 211, got {expected_count}."
        )
    return expected_count


def validate_foreign_keys(cur) -> int:
    expected = {}
    for table_name in IN_SCOPE_TABLES:
        for column_name, target in FK_TARGETS.items():
            constraint_name = f"{table_name}_{column_name}_fkey"
            expected[constraint_name] = (table_name, column_name, *target)

    cur.execute(
        """
        SELECT
            con.conname,
            src.relname AS source_table,
            src_col.attname AS source_column,
            tgt.relname AS target_table,
            tgt_col.attname AS target_column,
            con.confdeltype,
            con.confupdtype,
            con.convalidated,
            cardinality(con.conkey) AS source_column_count,
            cardinality(con.confkey) AS target_column_count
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

    actual_rows = cur.fetchall()
    actual = {row[0]: row[1:] for row in actual_rows}

    errors = []
    for constraint_name, expected_values in expected.items():
        row = actual.get(constraint_name)
        if row is None:
            errors.append(f"Missing FK: {constraint_name}")
            continue

        (
            source_table,
            source_column,
            target_table,
            target_column,
            delete_action,
            update_action,
            is_validated,
            source_count,
            target_count,
        ) = row
        actual_values = (
            source_table,
            source_column,
            target_table,
            target_column,
        )
        if actual_values != expected_values:
            errors.append(
                f"{constraint_name}: expected {expected_values}, got {actual_values}"
            )
        if delete_action != "r":
            errors.append(
                f"{constraint_name}: expected ON DELETE RESTRICT, "
                f"got PostgreSQL delete action code {delete_action!r}"
            )
        if update_action != "a":
            errors.append(
                f"{constraint_name}: expected ON UPDATE NO ACTION, "
                f"got PostgreSQL update action code {update_action!r}"
            )
        if not is_validated:
            errors.append(f"{constraint_name}: expected a validated FK constraint")
        if source_count != 1 or target_count != 1:
            errors.append(f"{constraint_name}: expected a single-column FK")

    if errors:
        raise RuntimeError("Foreign-key validation failed:\n- " + "\n- ".join(errors))

    if len(actual) != 126:
        raise RuntimeError(
            f"Expected 126 matching foreign keys, found {len(actual)}."
        )
    return len(actual)


def main() -> int:
    if not MIGRATION_PATH.is_file():
        raise FileNotFoundError(f"Migration file not found: {MIGRATION_PATH}")

    migration_sql = MIGRATION_PATH.read_text(encoding="utf-8-sig")
    if not migration_sql.strip():
        raise RuntimeError("Migration 032 SQL file is empty.")

    connection = get_database_connection()
    rollback_confirmed = False

    try:
        with connection.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s);", (ADVISORY_LOCK_ID,))
            cur.execute("SET LOCAL lock_timeout = '5s';")
            cur.execute("SET LOCAL statement_timeout = '60s';")

            cur.execute("SELECT current_database(), current_user, current_schema();")
            database_name, database_user, current_schema = cur.fetchone()
            print(f"Connected database: {database_name}")
            print(f"Database user: {database_user}")
            print(f"Current schema: {current_schema}")

            if database_name != EXPECTED_DATABASE_NAME:
                raise RuntimeError(
                    f"Refusing to validate migration against database "
                    f"{database_name!r}; expected {EXPECTED_DATABASE_NAME!r}."
                )

            if current_schema != "public":
                raise RuntimeError(
                    f"Expected current schema 'public', got {current_schema!r}."
                )

            validate_migration_history(cur)
            print("Migration history precondition passed: 031 recorded; 032 pending.")

            exception_signatures_before = {
                table: fetch_exception_signature(cur, table)
                for table in EXCEPTION_TABLES
            }
            print("Captured pre-migration signatures for all three exception tables.")

            print("Executing migration 032 inside the validation transaction...")
            cur.execute(migration_sql, prepare=False)
            print("Migration SQL executed successfully.")

            column_count = validate_columns(cur)
            print(f"Column validation passed: {column_count} expected columns.")

            fk_count = validate_foreign_keys(cur)
            print(f"Foreign-key validation passed: {fk_count} expected constraints.")

            exception_signatures_after = {
                table: fetch_exception_signature(cur, table)
                for table in EXCEPTION_TABLES
            }
            if exception_signatures_before != exception_signatures_after:
                raise RuntimeError(
                    "At least one approved exception table changed during validation."
                )
            print("Exception-table validation passed: no schema changes detected.")

            cur.execute(
                """
                SELECT COUNT(*)
                FROM public.schema_migrations
                WHERE version = %s;
                """,
                (MIGRATION_VERSION,),
            )
            if cur.fetchone()[0] != 0:
                raise RuntimeError(
                    "Migration 032 unexpectedly appeared in migration history."
                )
            print("Migration history remains unchanged inside the test transaction.")

        # Explicit rollback is intentional: even a successful validation must
        # leave the real database at migration 031.
        connection.rollback()
        rollback_confirmed = True
        print("\nROLLBACK completed. No migration 032 changes were committed.")
        print("Validation PASSED; database should remain at migration 031.")
        return 0

    except Exception:
        connection.rollback()
        rollback_confirmed = True
        print("\nValidation FAILED. Transaction rolled back; no changes committed.")
        raise

    finally:
        if not rollback_confirmed:
            connection.rollback()
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
