import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR))

from app.database.db import get_connection  # noqa: E402
from app.security.encryption import encrypt_value, is_encrypted, validate_encryption_config  # noqa: E402


# table -> columns holding user content. Safe to run repeatedly: values that are
# already encrypted (or NULL) are left alone.
ENCRYPTED_COLUMNS = {
    "emails": ("sender", "subject", "body", "snippet", "summary"),
    "users": ("access_token", "refresh_token"),
    "tasks": ("title", "description"),
    "meetings": ("title", "description"),
}


def migrate_table(cursor, table, fields, dry_run):
    """Encrypt plaintext values in `fields`. Returns scanned/already_encrypted/changed counts."""
    cursor.execute(f"SELECT id, {', '.join(fields)} FROM {table}")
    rows = cursor.fetchall()
    changed_count = 0
    encrypted_count = 0

    for row in rows:
        row_id = row[0]
        values = dict(zip(fields, row[1:]))
        encrypted_values = {field: encrypt_value(value) for field, value in values.items()}

        if all(value is None or is_encrypted(value) for value in values.values()):
            encrypted_count += 1

        if encrypted_values == values:
            continue

        changed_count += 1

        if dry_run:
            continue

        assignments = ", ".join(f"{field} = %s" for field in fields)
        cursor.execute(
            f"UPDATE {table} SET {assignments} WHERE id = %s",
            (*(encrypted_values[field] for field in fields), row_id),
        )

    return {"scanned": len(rows), "already_encrypted": encrypted_count, "changed": changed_count}


def run(dry_run):
    """Encrypt every table in one transaction. Returns per-table counts."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        stats = {
            table: migrate_table(cursor, table, fields, dry_run)
            for table, fields in ENCRYPTED_COLUMNS.items()
        }
        if dry_run:
            conn.rollback()
        else:
            conn.commit()
        return stats
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Encrypt existing plaintext email, task, meeting and OAuth token data.")
    parser.add_argument("--dry-run", action="store_true", help="Report changes without updating the database.")
    args = parser.parse_args()

    load_dotenv(ROOT_DIR / ".env")
    validate_encryption_config()

    stats = run(args.dry_run)

    action = "would encrypt" if args.dry_run else "encrypted"
    for table, counts in stats.items():
        print(
            f"{table.capitalize()}: scanned={counts['scanned']}, "
            f"already_encrypted={counts['already_encrypted']}, {action}={counts['changed']}"
        )


if __name__ == "__main__":
    main()
