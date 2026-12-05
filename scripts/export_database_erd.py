"""Export a machine-readable ERD for the live Urban Aanchol PostgreSQL schema.

Run from the project root:
    python scripts/export_database_erd.py

Reads DATABASE_URL from the project-root .env file.
Exports schema metadata only; it does not export business rows or modify the DB.

Output:
    docs/database/urban_aanchol_erd_v1.0.json
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import psycopg
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
SCHEMA_DIR = PROJECT_ROOT / "database" / "schema"
OUTPUT_DIR = PROJECT_ROOT / "docs" / "database"
OUTPUT_FILE = OUTPUT_DIR / "urban_aanchol_erd_v1.0.json"
EXPECTED_DATABASE_NAME = "urban_aanchol"
SCHEMA_NAME = "public"
MIGRATION_RE = re.compile(r"^(\d{3})_(.+)\.sql$")


def json_safe(value: Any) -> Any:
    """Convert common PostgreSQL/Python values into JSON-compatible values."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def action_name(code: str | None) -> str | None:
    return {
        "a": "NO ACTION",
        "r": "RESTRICT",
        "c": "CASCADE",
        "n": "SET NULL",
        "d": "SET DEFAULT",
    }.get(code, code)


def constraint_type_name(code: str) -> str:
    return {
        "p": "PRIMARY KEY",
        "u": "UNIQUE",
        "f": "FOREIGN KEY",
        "c": "CHECK",
        "x": "EXCLUSION",
        "t": "CONSTRAINT TRIGGER",
    }.get(code, code)


def get_database_metadata(conn) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                current_database(),
                current_user,
                current_schema(),
                current_setting('server_version'),
                now();
            """
        )
        database_name, database_user, current_schema, server_version, exported_at = cur.fetchone()

        if database_name != EXPECTED_DATABASE_NAME:
            raise RuntimeError(
                f"Refusing to export unexpected database {database_name!r}; "
                f"expected {EXPECTED_DATABASE_NAME!r}."
            )

        if current_schema != SCHEMA_NAME:
            raise RuntimeError(
                f"Expected current schema {SCHEMA_NAME!r}, got {current_schema!r}."
            )

        # Tables and table comments.
        cur.execute(
            """
            SELECT
                c.oid,
                c.relname,
                c.relkind,
                obj_description(c.oid, 'pg_class')
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = %s
              AND c.relkind IN ('r', 'p')
            ORDER BY c.relname;
            """,
            (SCHEMA_NAME,),
        )
        table_rows = cur.fetchall()
        tables: dict[str, dict[str, Any]] = {
            name: {
                "name": name,
                "schema": SCHEMA_NAME,
                "kind": "partitioned_table" if relkind == "p" else "table",
                "comment": comment,
                "columns": [],
                "constraints": [],
                "indexes": [],
            }
            for _, name, relkind, comment in table_rows
        }
        table_oids = {oid: name for oid, name, _, _ in table_rows}

        # Columns, including defaults, identity/generated-column metadata.
        cur.execute(
            """
            SELECT
                c.relname,
                a.attnum,
                a.attname,
                format_type(a.atttypid, a.atttypmod) AS formatted_type,
                t.typname AS internal_type_name,
                NOT a.attnotnull AS is_nullable,
                pg_get_expr(ad.adbin, ad.adrelid) AS default_expression,
                a.attidentity,
                a.attgenerated,
                col_description(c.oid, a.attnum) AS comment
            FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            JOIN pg_attribute AS a ON a.attrelid = c.oid
            JOIN pg_type AS t ON t.oid = a.atttypid
            LEFT JOIN pg_attrdef AS ad
              ON ad.adrelid = c.oid
             AND ad.adnum = a.attnum
            WHERE n.nspname = %s
              AND c.relkind IN ('r', 'p')
              AND a.attnum > 0
              AND NOT a.attisdropped
            ORDER BY c.relname, a.attnum;
            """,
            (SCHEMA_NAME,),
        )
        for (
            table_name,
            ordinal,
            column_name,
            formatted_type,
            internal_type,
            is_nullable,
            default_expression,
            identity_code,
            generated_code,
            comment,
        ) in cur.fetchall():
            tables[table_name]["columns"].append(
                {
                    "ordinal_position": ordinal,
                    "name": column_name,
                    "postgresql_type": formatted_type,
                    "internal_type_name": internal_type,
                    "nullable": is_nullable,
                    "default_expression": default_expression,
                    "identity": (
                        {"generation": "ALWAYS" if identity_code == "a" else "BY DEFAULT"}
                        if identity_code
                        else None
                    ),
                    "generated": (
                        {"kind": "STORED" if generated_code == "s" else generated_code}
                        if generated_code
                        else None
                    ),
                    "comment": comment,
                }
            )

        # Constraints. FK target columns are preserved in declared order.
        cur.execute(
            """
            SELECT
                src.relname AS source_table,
                con.conname,
                con.contype,
                pg_get_constraintdef(con.oid, true) AS definition,
                con.condeferrable,
                con.condeferred,
                con.convalidated,
                ARRAY(
                    SELECT src_att.attname
                    FROM unnest(con.conkey) WITH ORDINALITY AS k(attnum, ord)
                    JOIN pg_attribute AS src_att
                      ON src_att.attrelid = con.conrelid
                     AND src_att.attnum = k.attnum
                    ORDER BY k.ord
                ) AS source_columns,
                tgt.relname AS target_table,
                CASE WHEN con.contype = 'f' THEN ARRAY(
                    SELECT tgt_att.attname
                    FROM unnest(con.confkey) WITH ORDINALITY AS k(attnum, ord)
                    JOIN pg_attribute AS tgt_att
                      ON tgt_att.attrelid = con.confrelid
                     AND tgt_att.attnum = k.attnum
                    ORDER BY k.ord
                ) ELSE NULL END AS target_columns,
                con.confupdtype,
                con.confdeltype,
                con.confmatchtype
            FROM pg_constraint AS con
            JOIN pg_class AS src ON src.oid = con.conrelid
            JOIN pg_namespace AS src_ns ON src_ns.oid = src.relnamespace
            LEFT JOIN pg_class AS tgt ON tgt.oid = con.confrelid
            WHERE src_ns.nspname = %s
            ORDER BY src.relname, con.conname;
            """,
            (SCHEMA_NAME,),
        )

        relationships = []
        for row in cur.fetchall():
            (
                source_table,
                constraint_name,
                constraint_code,
                definition,
                deferrable,
                initially_deferred,
                validated,
                source_columns,
                target_table,
                target_columns,
                update_code,
                delete_code,
                match_code,
            ) = row

            constraint = {
                "name": constraint_name,
                "type": constraint_type_name(constraint_code),
                "definition": definition,
                "columns": list(source_columns or []),
                "deferrable": deferrable,
                "initially_deferred": initially_deferred,
                "validated": validated,
            }

            if constraint_code == "f":
                constraint["references"] = {
                    "schema": SCHEMA_NAME,
                    "table": target_table,
                    "columns": list(target_columns or []),
                }
                constraint["on_update"] = action_name(update_code)
                constraint["on_delete"] = action_name(delete_code)
                constraint["match_type"] = {
                    "s": "SIMPLE",
                    "f": "FULL",
                    "p": "PARTIAL",
                }.get(match_code, match_code)

                relationships.append(
                    {
                        "constraint_name": constraint_name,
                        "from": {
                            "schema": SCHEMA_NAME,
                            "table": source_table,
                            "columns": list(source_columns or []),
                        },
                        "to": {
                            "schema": SCHEMA_NAME,
                            "table": target_table,
                            "columns": list(target_columns or []),
                        },
                        "on_update": action_name(update_code),
                        "on_delete": action_name(delete_code),
                        "deferrable": deferrable,
                        "validated": validated,
                        "definition": definition,
                    }
                )

            tables[source_table]["constraints"].append(constraint)

        # Indexes, including indexes backing PK/UNIQUE constraints.
        cur.execute(
            """
            SELECT
                tbl.relname AS table_name,
                idx.relname AS index_name,
                am.amname AS access_method,
                i.indisunique,
                i.indisprimary,
                i.indisvalid,
                i.indisready,
                pg_get_expr(i.indpred, i.indrelid) AS predicate,
                pg_get_indexdef(i.indexrelid) AS definition
            FROM pg_index AS i
            JOIN pg_class AS tbl ON tbl.oid = i.indrelid
            JOIN pg_namespace AS ns ON ns.oid = tbl.relnamespace
            JOIN pg_class AS idx ON idx.oid = i.indexrelid
            JOIN pg_am AS am ON am.oid = idx.relam
            WHERE ns.nspname = %s
            ORDER BY tbl.relname, idx.relname;
            """,
            (SCHEMA_NAME,),
        )
        for (
            table_name,
            index_name,
            access_method,
            is_unique,
            is_primary,
            is_valid,
            is_ready,
            predicate,
            definition,
        ) in cur.fetchall():
            tables[table_name]["indexes"].append(
                {
                    "name": index_name,
                    "access_method": access_method,
                    "unique": is_unique,
                    "primary": is_primary,
                    "valid": is_valid,
                    "ready": is_ready,
                    "predicate": predicate,
                    "definition": definition,
                }
            )

        # Sequences, including identity/serial sequences and standalone sequences.
        cur.execute(
            """
            SELECT
                seq.relname AS sequence_name,
                format_type(ps.seqtypid, NULL) AS data_type,
                ps.seqstart,
                ps.seqincrement,
                ps.seqmin,
                ps.seqmax,
                ps.seqcache,
                ps.seqcycle,
                owner_table.relname AS owned_by_table,
                owner_column.attname AS owned_by_column,
                dep.deptype
            FROM pg_class AS seq
            JOIN pg_namespace AS ns ON ns.oid = seq.relnamespace
            JOIN pg_sequence AS ps ON ps.seqrelid = seq.oid
            LEFT JOIN LATERAL (
                SELECT d.refobjid, d.refobjsubid, d.deptype
                FROM pg_depend AS d
                WHERE d.classid = 'pg_class'::regclass
                  AND d.objid = seq.oid
                  AND d.refclassid = 'pg_class'::regclass
                  AND d.deptype IN ('a', 'i')
                ORDER BY CASE d.deptype WHEN 'i' THEN 0 ELSE 1 END
                LIMIT 1
            ) AS dep ON true
            LEFT JOIN pg_class AS owner_table ON owner_table.oid = dep.refobjid
            LEFT JOIN pg_attribute AS owner_column
              ON owner_column.attrelid = dep.refobjid
             AND owner_column.attnum = dep.refobjsubid
            WHERE ns.nspname = %s
              AND seq.relkind = 'S'
            ORDER BY seq.relname;
            """,
            (SCHEMA_NAME,),
        )
        sequences = []
        for row in cur.fetchall():
            (
                sequence_name,
                data_type,
                start_value,
                increment_by,
                min_value,
                max_value,
                cache_size,
                cycle,
                owner_table,
                owner_column,
                dependency_type,
            ) = row
            sequences.append(
                {
                    "name": sequence_name,
                    "schema": SCHEMA_NAME,
                    "data_type": data_type,
                    "start": start_value,
                    "increment": increment_by,
                    "minimum": min_value,
                    "maximum": max_value,
                    "cache": cache_size,
                    "cycle": cycle,
                    "owned_by": (
                        {"table": owner_table, "column": owner_column}
                        if owner_table and owner_column
                        else None
                    ),
                    "ownership_kind": (
                        "IDENTITY" if dependency_type == "i"
                        else "SERIAL_OR_OWNED" if dependency_type == "a"
                        else None
                    ),
                }
            )

        # Enum definitions used by schema columns.
        cur.execute(
            """
            SELECT
                t.typname,
                array_agg(e.enumlabel ORDER BY e.enumsortorder) AS labels
            FROM pg_type AS t
            JOIN pg_namespace AS n ON n.oid = t.typnamespace
            JOIN pg_enum AS e ON e.enumtypid = t.oid
            WHERE n.nspname = %s
            GROUP BY t.typname
            ORDER BY t.typname;
            """,
            (SCHEMA_NAME,),
        )
        enum_types = [
            {"name": name, "labels": list(labels)}
            for name, labels in cur.fetchall()
        ]

        # Migration history, if the migration runner has created it.
        cur.execute("SELECT to_regclass(%s);", (f"{SCHEMA_NAME}.schema_migrations",))
        has_migration_history = cur.fetchone()[0] is not None
        migration_history = []
        if has_migration_history:
            cur.execute(
                """
                SELECT version, description, applied_at
                FROM public.schema_migrations
                ORDER BY version;
                """
            )
            migration_history = [
                {
                    "version": version,
                    "description": description,
                    "applied_at": applied_at.isoformat() if applied_at else None,
                }
                for version, description, applied_at in cur.fetchall()
            ]

    # Match migration files in the repository with database migration history.
    applied_by_version = {
        row["version"]: row for row in migration_history
    }
    migration_files = []
    if SCHEMA_DIR.is_dir():
        for path in sorted(SCHEMA_DIR.glob("*.sql")):
            match = MIGRATION_RE.match(path.name)
            if not match:
                continue
            version = match.group(1)
            history_row = applied_by_version.get(version)
            verified_baseline_covers_legacy = (
                version.isdigit()
                and int(version) <= 17
                and applied_by_version.get("017", {}).get("description", "").startswith(
                    "Verified legacy database baseline"
                )
            )
            if history_row is not None:
                migration_status = "recorded_as_applied"
            elif verified_baseline_covers_legacy:
                migration_status = "covered_by_verified_baseline_017"
            else:
                migration_status = "not_recorded_as_applied"
            migration_files.append(
                {
                    "version": version,
                    "filename": path.name,
                    "file_description": match.group(2),
                    "status": migration_status,
                    "recorded_description": (
                        history_row["description"] if history_row else None
                    ),
                }
            )

    return {
        "erd_format": "urban_aanchol_postgresql_erd",
        "format_version": "1.0.0",
        "exported_at": exported_at.isoformat(),
        "database": {
            "name": database_name,
            "connected_as": database_user,
            "schema": SCHEMA_NAME,
            "postgresql_server_version": server_version,
        },
        "scope": {
            "source_of_truth": "Live PostgreSQL system catalogs for the public schema.",
            "includes": [
                "Base and partitioned tables",
                "Columns, PostgreSQL types, nullability, defaults and identity/generated metadata",
                "Primary, unique, foreign-key, check and exclusion constraints",
                "Foreign-key relationships with update/delete actions",
                "Indexes and index definitions",
                "Sequences and ownership",
                "Public-schema enum types",
                "Migration history and repository migration-file inventory",
            ],
            "excludes": [
                "Business table rows",
                "Passwords, secrets and DATABASE_URL",
                "Views and materialized views",
                "Functions, procedures and triggers",
                "Roles and grants",
            ],
            "relationship_rule": "Only database-enforced foreign keys are represented as relationships. No relationship is inferred from similarly named columns.",
        },
        "table_count": len(tables),
        "relationship_count": len(relationships),
        "sequence_count": len(sequences),
        "tables": [tables[name] for name in sorted(tables)],
        "relationships": relationships,
        "sequences": sequences,
        "enum_types": enum_types,
        "migration_history": migration_history,
        "migration_files": migration_files,
    }


def main() -> int:
    if not ENV_FILE.is_file():
        raise FileNotFoundError(f"Project .env file not found: {ENV_FILE}")

    load_dotenv(ENV_FILE, override=False)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured in the project .env file.")

    with psycopg.connect(database_url) as conn:
        metadata = get_database_metadata(conn)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Write beside the destination so os.replace remains atomic on this filesystem.
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\\n",
            dir=OUTPUT_DIR,
            prefix=f".{OUTPUT_FILE.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(metadata, temporary_file, indent=2, ensure_ascii=False)
            temporary_file.write("\\n")

        # Re-open and validate the complete JSON before replacing the existing ERD.
        with temporary_path.open("r", encoding="utf-8") as generated_file:
            verified_metadata = json.load(generated_file)

        if (
            verified_metadata.get("erd_format") != "urban_aanchol_postgresql_erd"
            or verified_metadata.get("database", {}).get("name")
            != EXPECTED_DATABASE_NAME
            or not isinstance(verified_metadata.get("tables"), list)
        ):
            raise RuntimeError("Generated ERD failed its content validation.")

        os.replace(temporary_path, OUTPUT_FILE)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    print(f"Database: {metadata['database']['name']}")
    print(f"Schema: {metadata['database']['schema']}")
    print(f"Tables: {metadata['table_count']}")
    print(f"Foreign-key relationships: {metadata['relationship_count']}")
    print(f"Sequences: {metadata['sequence_count']}")
    print(f"Applied migration records: {len(metadata['migration_history'])}")
    print(f"Migration SQL files found: {len(metadata['migration_files'])}")
    print(f"ERD JSON written to: {OUTPUT_FILE.relative_to(PROJECT_ROOT)}")
    print("Export contains schema metadata only; no business rows were exported.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
