"""SQL safety guardrails."""
import sqlparse, re

BLOCKED = {"INSERT","UPDATE","DELETE","DROP","TRUNCATE","ALTER","CREATE","REPLACE","EXEC","EXECUTE"}

def validate_sql(sql: str) -> tuple[bool, str]:
    sql_clean = sql.strip().rstrip(";")
    # Parse and check statement type
    parsed = sqlparse.parse(sql_clean)
    for stmt in parsed:
        stmt_type = stmt.get_type()
        if stmt_type and stmt_type.upper() != "SELECT":
            return False, f"Blocked: only SELECT statements allowed (got {stmt_type})"
    # Keyword check (extra safety)
    upper = sql_clean.upper()
    for kw in BLOCKED:
        if re.search(rf'\b{kw}\b', upper):
            return False, f"Blocked keyword: {kw}"
    return True, "OK"

def add_limit(sql: str, max_rows: int = 1000) -> str:
    upper = sql.upper()
    if "LIMIT" not in upper:
        return sql.rstrip(";") + f" LIMIT {max_rows}"
    return sql
