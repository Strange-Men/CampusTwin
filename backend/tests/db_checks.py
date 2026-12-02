from sqlalchemy import inspect, text
from sqlalchemy.orm import Session


def foreign_key_violations(session: Session) -> list[tuple[str, str]]:
    """Inspect actual rows for every reflected FK, like SQLite foreign_key_check."""
    inspector = inspect(session.get_bind())
    quote = session.get_bind().dialect.identifier_preparer.quote
    violations: list[tuple[str, str]] = []
    for table in inspector.get_table_names():
        for fk in inspector.get_foreign_keys(table):
            parent = quote(fk["referred_table"])
            if fk["referred_schema"]:
                parent = quote(fk["referred_schema"]) + "." + parent
            pairs = list(zip(fk["constrained_columns"], fk["referred_columns"], strict=True))
            join = " AND ".join(f"c.{quote(a)} = p.{quote(b)}" for a, b in pairs)
            nonnull = " AND ".join(f"c.{quote(a)} IS NOT NULL" for a, _ in pairs)
            missing = f"p.{quote(pairs[0][1])} IS NULL"
            query = f"SELECT 1 FROM {quote(table)} c LEFT JOIN {parent} p ON {join}"
            if session.execute(text(query + f" WHERE {nonnull} AND {missing} LIMIT 1")).first():
                violations.append((table, fk["name"] or "unnamed"))
    return violations
