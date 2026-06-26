"""
Prompt version registry — "Git for prompts".

Provides:
  register_version(name, content, description) -> version_id
  list_versions(name?)                         -> list of version records
  diff_versions(v1_id, v2_id)                 -> unified diff string
  get_version(version_id)                      -> version record
  experiment_count(version_id)                 -> int
"""
import sqlite3
import hashlib
import difflib
from datetime import datetime
from pathlib import Path
from typing import Optional

DB = Path(__file__).parent.parent / "prompts.db"


def _get_conn() -> sqlite3.Connection:
    if not DB.exists():
        raise FileNotFoundError(
            f"Database not found at {DB}. Run the API server once to initialise the schema."
        )
    return sqlite3.connect(DB)


def _ensure_columns():
    """Add columns introduced by this module if they don't exist yet."""
    conn = sqlite3.connect(DB)
    try:
        conn.execute("ALTER TABLE versions ADD COLUMN content_hash TEXT")
    except sqlite3.OperationalError:
        pass  # column already exists
    conn.commit()
    conn.close()


def register_version(name: str, content: str, description: str = "") -> str:
    """
    Save a new prompt version.
    The version string is derived automatically as v1, v2, … for the given name.
    Returns the version record ID (8-char hex).
    """
    _ensure_columns()
    content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
    conn = sqlite3.connect(DB)

    # Determine next version number
    existing = conn.execute(
        "SELECT version FROM versions WHERE name=? ORDER BY created_at", (name,)
    ).fetchall()
    version = f"v{len(existing) + 1}"

    vid = hashlib.md5(f"{name}:{version}:{content_hash}".encode()).hexdigest()[:8]
    conn.execute(
        """
        INSERT OR REPLACE INTO versions
            (id, name, version, template, description, created_at, is_active, content_hash)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (vid, name, version, content, description, datetime.now().isoformat(), content_hash),
    )
    conn.commit()
    conn.close()
    print(f"Registered {name} {version} (id={vid}, hash={content_hash})")
    return vid


def get_version(version_id: str) -> Optional[dict]:
    """Fetch a single version record by ID."""
    conn = _get_conn()
    row = conn.execute(
        "SELECT id, name, version, template, description, created_at, is_active FROM versions WHERE id=?",
        (version_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    cols = ["id", "name", "version", "template", "description", "created_at", "is_active"]
    return dict(zip(cols, row))


def list_versions(name: Optional[str] = None) -> list[dict]:
    """
    List all prompt versions, optionally filtered by prompt name.
    Includes experiment_count for each version.
    """
    conn = _get_conn()
    if name:
        rows = conn.execute(
            "SELECT id, name, version, description, created_at, is_active FROM versions WHERE name=? ORDER BY created_at DESC",
            (name,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, name, version, description, created_at, is_active FROM versions ORDER BY name, created_at DESC"
        ).fetchall()

    cols = ["id", "name", "version", "description", "created_at", "is_active"]
    results = []
    for row in rows:
        record = dict(zip(cols, row))
        record["experiment_count"] = experiment_count(record["id"], conn)
        results.append(record)

    conn.close()
    return results


def experiment_count(version_id: str, conn: Optional[sqlite3.Connection] = None) -> int:
    """Return how many experiments reference this version string."""
    _close = conn is None
    if conn is None:
        conn = _get_conn()
    # A version participates in an experiment when its version string appears in the
    # experiment's variants JSON array.
    version_row = conn.execute(
        "SELECT name, version FROM versions WHERE id=?", (version_id,)
    ).fetchone()
    if not version_row:
        count = 0
    else:
        _, version_str = version_row
        rows = conn.execute(
            "SELECT COUNT(*) FROM experiments WHERE variants LIKE ?",
            (f'%"{version_str}"%',),
        ).fetchone()
        count = rows[0] if rows else 0
    if _close:
        conn.close()
    return count


def diff_versions(v1_id: str, v2_id: str) -> str:
    """
    Return a unified diff between two prompt versions.
    Shows line-level additions and deletions.
    """
    conn = _get_conn()
    row1 = conn.execute("SELECT name, version, template FROM versions WHERE id=?", (v1_id,)).fetchone()
    row2 = conn.execute("SELECT name, version, template FROM versions WHERE id=?", (v2_id,)).fetchone()
    conn.close()

    if not row1:
        return f"Version {v1_id} not found."
    if not row2:
        return f"Version {v2_id} not found."

    name1, ver1, tmpl1 = row1
    name2, ver2, tmpl2 = row2

    lines1 = tmpl1.splitlines(keepends=True)
    lines2 = tmpl2.splitlines(keepends=True)

    diff = difflib.unified_diff(
        lines1,
        lines2,
        fromfile=f"{name1} {ver1} (id={v1_id})",
        tofile=f"{name2} {ver2} (id={v2_id})",
        lineterm="",
    )
    result = "\n".join(diff)
    return result if result else "(no differences)"


def print_versions_table(name: Optional[str] = None):
    """Pretty-print the version registry to stdout."""
    versions = list_versions(name)
    if not versions:
        print("No versions registered.")
        return
    print(f"\n{'ID':>10}  {'Name':<20}  {'Ver':>4}  {'Active':>6}  {'Experiments':>11}  {'Created':<19}  Description")
    print("-" * 100)
    for v in versions:
        active = "yes" if v["is_active"] else ""
        print(
            f"{v['id']:>10}  {v['name']:<20}  {v['version']:>4}  {active:>6}  "
            f"{v['experiment_count']:>11}  {v['created_at'][:19]:<19}  {v['description']}"
        )


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage:")
        print("  python version_manager.py list [name]")
        print("  python version_manager.py register <name> <content> [description]")
        print("  python version_manager.py diff <id1> <id2>")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "list":
        name_filter = sys.argv[2] if len(sys.argv) > 2 else None
        print_versions_table(name_filter)

    elif cmd == "register":
        if len(sys.argv) < 4:
            print("Usage: python version_manager.py register <name> <content> [description]")
            sys.exit(1)
        name = sys.argv[2]
        content = sys.argv[3]
        desc = sys.argv[4] if len(sys.argv) > 4 else ""
        vid = register_version(name, content, desc)
        print(f"Registered version id: {vid}")

    elif cmd == "diff":
        if len(sys.argv) < 4:
            print("Usage: python version_manager.py diff <id1> <id2>")
            sys.exit(1)
        print(diff_versions(sys.argv[2], sys.argv[3]))

    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)
