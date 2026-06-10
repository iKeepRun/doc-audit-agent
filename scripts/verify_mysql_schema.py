#!/usr/bin/env python3
"""Final verification of doc_audit_agent schema."""
import pymysql

HOST = "127.0.0.1"
PORT = 3306
USER = "root"
PASSWORD = "123456"
DB = "doc_audit_agent"

conn = pymysql.connect(host=HOST, port=PORT, user=USER, password=PASSWORD, charset="utf8mb4")
conn.select_db(DB)
cur = conn.cursor()

# 1. Tables
cur.execute("SHOW TABLES")
tables = [r[0] for r in cur.fetchall()]
print(f"=== TABLES: {len(tables)} ===")
for t in sorted(tables):
    print(f"  - {t}")

# 2. Foreign keys
cur.execute(
    f"""SELECT TABLE_NAME, CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME
       FROM information_schema.KEY_COLUMN_USAGE
       WHERE TABLE_SCHEMA = '{DB}' AND REFERENCED_TABLE_NAME IS NOT NULL
       ORDER BY TABLE_NAME"""
)
fks = cur.fetchall()
print(f"\n=== FOREIGN KEYS: {len(fks)} ===")

# 3. Triggers
cur.execute(
    f"""SELECT TRIGGER_NAME, EVENT_MANIPULATION, EVENT_OBJECT_TABLE
       FROM information_schema.TRIGGERS
       WHERE TRIGGER_SCHEMA = '{DB}' ORDER BY TRIGGER_NAME"""
)
triggers = cur.fetchall()
print(f"\n=== TRIGGERS: {len(triggers)} ===")
for t in triggers:
    print(f"  - {t[0]} ({t[1]}) on {t[2]}")

# 4. CHECK constraints
cur.execute(
    f"""SELECT CONSTRAINT_NAME, CHECK_CLAUSE
       FROM information_schema.CHECK_CONSTRAINTS
       WHERE CONSTRAINT_SCHEMA = '{DB}' ORDER BY CONSTRAINT_NAME"""
)
checks = cur.fetchall()
print(f"\n=== CHECK CONSTRAINTS: {len(checks)} ===")
# Show first 10
for c in checks[:10]:
    print(f"  - {c[0]}")
print(f"  ... (and {len(checks) - 10} more)")

# 5. Indexes
cur.execute(
    f"""SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE
       FROM information_schema.STATISTICS
       WHERE TABLE_SCHEMA = '{DB}' AND INDEX_NAME != 'PRIMARY'
       ORDER BY TABLE_NAME, INDEX_NAME"""
)
idx = cur.fetchall()
print(f"\n=== INDEXES: {len(idx)} ===")

# 6. Test R-3 append-only enforcement
print("\n=== R-3 APPEND-ONLY TEST ===")
try:
    cur.execute(
        "INSERT INTO reviewer (persona_role, display_name, email, role, tenant_id) VALUES ('p_a', 'R3Test', 'r3test@x.com', 'qa', 't1')"
    )
    rid = cur.lastrowid
    cur.execute(
        "INSERT INTO document (status, sha256, original_filename, mime_type, byte_size, uploaded_by, object_key) VALUES ('pending', %s, 'r3test.txt', 'text/plain', 1, %s, 'k')",
        ('a' * 64, rid),
    )
    did = cur.lastrowid
    cur.execute(
        "INSERT INTO document_upload (document_id, type, uploaded_by) VALUES (%s, 'drag', %s)",
        (did, rid),
    )
    uid = cur.lastrowid
    print(f"  [OK] insert: document_upload.id={uid}")
    # Try UPDATE
    try:
        cur.execute(f"UPDATE document_upload SET type='click' WHERE id={uid}")
        print("  [FAIL] UPDATE succeeded - trigger NOT enforced")
    except pymysql.err.OperationalError as e:
        if "E_AUDIT_IMMUTABLE" in str(e):
            print(f"  [OK] UPDATE rejected: E_AUDIT_IMMUTABLE")
        else:
            print(f"  [?] UPDATE failed (other): {e}")
    # Try DELETE
    try:
        cur.execute(f"DELETE FROM document_upload WHERE id={uid}")
        print("  [FAIL] DELETE succeeded - trigger NOT enforced")
    except pymysql.err.OperationalError as e:
        if "E_AUDIT_IMMUTABLE" in str(e):
            print(f"  [OK] DELETE rejected: E_AUDIT_IMMUTABLE")
        else:
            print(f"  [?] DELETE failed (other): {e}")
    # Cleanup
    cur.execute("SET FOREIGN_KEY_CHECKS = 0")
    cur.execute(f"DELETE FROM document_upload WHERE id={uid}")
    cur.execute(f"DELETE FROM document WHERE id={did}")
    cur.execute(f"DELETE FROM reviewer WHERE id={rid}")
    cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    print("  [OK] cleanup done")
except Exception as e:
    print(f"  [ERR] test setup failed: {e}")

# 7. Charset & collation
cur.execute(
    f"SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = '{DB}'"
)
print(f"\n=== CHARSET: {cur.fetchone()} ===")

# 8. Spot check key tables
print("\n=== SPOT-CHECK KEY TABLES ===")
for tbl in ["document", "risk_item", "audit_trace", "agent_step"]:
    cur.execute(f"SHOW CREATE TABLE {tbl}")
    ddl = cur.fetchone()[1]
    print(f"\n--- {tbl} ({len(ddl)} chars) ---")
    # Print first 30 lines
    for line in ddl.split("\n")[:20]:
        print(f"  {line}")

cur.close()
conn.close()
print("\n[OK] Verification complete")
