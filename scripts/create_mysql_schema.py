#!/usr/bin/env python3
"""Create doc_audit_agent MySQL database + 22 tables + 14 triggers (v2)."""
import pymysql
import re
import sys

HOST = "127.0.0.1"
PORT = 3306
USER = "root"
PASSWORD = "123456"
DB = "doc_audit_agent"

DDL_FILE = r"d:\_project\vibe_coding\doc-audit-agent\docs\06_系统架构设计\data_model_spec-v1.0.md"
content = open(DDL_FILE, encoding="utf-8").read()

# Extract the DDL block (between first ```sql and next ```)
start = content.find("```sql")
end = content.find("```", start + 6)
SQL_BODY = content[start + 6 : end].strip()

# ---- Step 1: Extract & process triggers ----
m = re.search(r"DELIMITER //(.+?)DELIMITER ;", SQL_BODY, re.DOTALL)
if not m:
    print("ERROR: trigger block not found"); sys.exit(1)

TRIGGERS_RAW = m.group(1)
TRIGGERS_BODY = re.sub(r"DELIMITER\s*//?", "", TRIGGERS_RAW)
TRIGGERS_BODY = re.sub(r"END//", "END", TRIGGERS_BODY)
# Each CREATE TRIGGER ends with END; (after our replace)
# Split on top-level END; is non-trivial; instead split on "CREATE TRIGGER" and re-prepend
parts = re.split(r"(?=CREATE\s+TRIGGER\s+)", TRIGGERS_BODY)
trigger_stmts = []
for p in parts:
    s = p.strip().rstrip(";").strip()
    if s and "CREATE TRIGGER" in s.upper():
        trigger_stmts.append(s)
print(f"[INFO] Parsed {len(trigger_stmts)} trigger statements")

# ---- Step 2: Process table DDL ----
TABLE_SQL = SQL_BODY[: m.start()].strip()

def split_sql(sql: str):
    """Split SQL on top-level ;, skipping -- comments."""
    out = []
    buf = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        buf.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(buf).strip().rstrip(";").strip()
            if stmt:
                out.append(stmt)
            buf = []
    if buf:
        stmt = "\n".join(buf).strip()
        if stmt:
            out.append(stmt)
    return out

table_stmts_raw = split_sql(TABLE_SQL)
print(f"[INFO] Parsed {len(table_stmts_raw)} raw table statements")

# ---- Step 3: Rename CHECK constraints to be unique per table ----
# Extract table name from CREATE TABLE statement, then prefix all chk_* names
def prefix_check_constraints(stmt: str) -> str:
    # Extract table name
    m = re.search(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?(\w+)`?", stmt, re.IGNORECASE)
    if not m:
        return stmt
    table = m.group(1)
    # Replace CONSTRAINT chk_X with CONSTRAINT chk_<table>_X
    # Use \g<1> to avoid backref collision
    new_stmt = re.sub(
        r"CONSTRAINT\s+(chk_\w+)",
        lambda m2: f"CONSTRAINT chk_{table}_{m2.group(1)[4:]}",
        stmt,
        flags=re.IGNORECASE,
    )
    return new_stmt

table_stmts = [prefix_check_constraints(s) for s in table_stmts_raw]
print(f"[INFO] All CHECK constraints prefixed with table name (uniqueness guaranteed)")

# ---- Step 4: Connect & execute ----
print(f"[INFO] Connecting to MySQL {HOST}:{PORT} as {USER}...")
conn = pymysql.connect(
    host=HOST, port=PORT, user=USER, password=PASSWORD,
    autocommit=True, charset="utf8mb4",
)
cur = conn.cursor()

# Drop database if exists (clean slate for dev)
cur.execute(f"DROP DATABASE IF EXISTS {DB}")
print(f"[OK] Dropped database (if existed): {DB}")

# Create database
cur.execute(
    f"CREATE DATABASE {DB} DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
)
print(f"[OK] Created database: {DB}")

# Switch to new DB
conn.select_db(DB)

# Disable FK checks for table creation
cur.execute("SET FOREIGN_KEY_CHECKS = 0")

# Execute table DDL
ok_tables = []
err_tables = []
for i, stmt in enumerate(table_stmts, 1):
    first_line = stmt.split("\n")[0][:80]
    try:
        cur.execute(stmt)
        ok_tables.append(first_line)
        print(f"[OK] Table {i:2d}/{len(table_stmts)}: {first_line}")
    except Exception as e:
        err_tables.append((first_line, str(e)))
        print(f"[ERR] Table {i:2d}: {first_line}")
        print(f"      {e}")

cur.execute("SET FOREIGN_KEY_CHECKS = 1")
print(f"[OK] FK checks re-enabled ({len(ok_tables)} tables created, {len(err_tables)} errors)")

# Execute triggers
ok_trig = []
err_trig = []
for i, stmt in enumerate(trigger_stmts, 1):
    first_line = stmt.split("\n")[0][:80]
    try:
        cur.execute(stmt)
        ok_trig.append(first_line)
        print(f"[OK] Trigger {i:2d}/{len(trigger_stmts)}: {first_line}")
    except Exception as e:
        err_trig.append((first_line, str(e)))
        print(f"[ERR] Trigger {i:2d}: {first_line}")
        print(f"      {e}")

# ---- VERIFICATION ----
print()
print("=" * 60)
print("VERIFICATION")
print("=" * 60)

cur.execute("SHOW DATABASES")
dbs = [r[0] for r in cur.fetchall()]
print(f"[1] doc_audit_agent in SHOW DATABASES: {DB in dbs}")

cur.execute(f"SHOW TABLES FROM {DB}")
tables = [r[0] for r in cur.fetchall()]
print(f"[2] Table count: {len(tables)} (expected 22)")

cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.KEY_COLUMN_USAGE
       WHERE TABLE_SCHEMA = '{DB}' AND REFERENCED_TABLE_NAME IS NOT NULL"""
)
fk_count = cur.fetchone()[0]
print(f"[3] Foreign key count: {fk_count}")

cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.TABLE_CONSTRAINTS
       WHERE TABLE_SCHEMA = '{DB}' AND CONSTRAINT_TYPE = 'UNIQUE'"""
)
uk_count = cur.fetchone()[0]
print(f"[4] UNIQUE constraint count: {uk_count}")

cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.CHECK_CONSTRAINTS
       WHERE CONSTRAINT_SCHEMA = '{DB}'"""
)
check_count = cur.fetchone()[0]
print(f"[5] CHECK constraint count: {check_count}")

cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.TRIGGERS
       WHERE TRIGGER_SCHEMA = '{DB}'"""
)
trig_count = cur.fetchone()[0]
print(f"[6] Trigger count: {trig_count} (expected 14)")

cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.STATISTICS
       WHERE TABLE_SCHEMA = '{DB}' AND INDEX_NAME != 'PRIMARY'"""
)
idx_count = cur.fetchone()[0]
print(f"[7] Index (non-PRIMARY) count: {idx_count}")

# Charset check
cur.execute(
    f"""SELECT DEFAULT_CHARACTER_SET_NAME, DEFAULT_COLLATION_NAME
       FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = '{DB}'"""
)
row = cur.fetchone()
print(f"[8] Charset: {row[0]} / Collation: {row[1]} (expected utf8mb4 / utf8mb4_unicode_ci)")

# Spot-check: SHOW CREATE TABLE document (must succeed)
if "document" in tables:
    cur.execute("SHOW CREATE TABLE document")
    ddl_doc = cur.fetchone()[1]
    print(f"[9] SHOW CREATE TABLE document OK ({len(ddl_doc)} chars)")
else:
    print("[9] document table MISSING")

# Spot-check: SHOW CREATE TABLE risk_item
if "risk_item" in tables:
    cur.execute("SHOW CREATE TABLE risk_item")
    ddl_ri = cur.fetchone()[1]
    print(f"[10] SHOW CREATE TABLE risk_item OK ({len(ddl_ri)} chars)")
else:
    print("[10] risk_item table MISSING")

# Spot-check: SHOW CREATE TABLE audit_trace
if "audit_trace" in tables:
    cur.execute("SHOW CREATE TABLE audit_trace")
    ddl_at = cur.fetchone()[1]
    print(f"[11] SHOW CREATE TABLE audit_trace OK ({len(ddl_at)} chars)")
else:
    print("[11] audit_trace table MISSING")

# Sample triggers
cur.execute(
    f"""SELECT TRIGGER_NAME, EVENT_MANIPULATION, EVENT_OBJECT_TABLE
       FROM information_schema.TRIGGERS
       WHERE TRIGGER_SCHEMA = '{DB}'
       ORDER BY TRIGGER_NAME LIMIT 6"""
)
print(f"[12] Sample triggers (first 6 of {trig_count}):")
for r in cur.fetchall():
    print(f"     - {r[0]} ({r[1]}) on {r[2]}")

# Test R-3 append-only by trying an UPDATE on document_upload (should fail)
print()
print("=" * 60)
print("R-3 APPEND-ONLY ENFORCEMENT TEST")
print("=" * 60)
if "document_upload" in tables:
    # Insert a test row
    try:
        cur.execute(
            "INSERT INTO reviewer (persona_role, display_name, email, role, tenant_id) VALUES ('p_a', 'Test', 'test@x.com', 'tester', 't1')"
        )
        reviewer_id = cur.lastrowid
        cur.execute(
            "INSERT INTO document (status, sha256, original_filename, mime_type, byte_size, uploaded_by, object_key) VALUES ('pending', 'a'*64, 't.txt', 'text/plain', 100, %s, 'k')",
            (reviewer_id,),
        )
        doc_id = cur.lastrowid
        cur.execute(
            "INSERT INTO document_upload (document_id, type, uploaded_by) VALUES (%s, 'drag', %s)",
            (doc_id, reviewer_id),
        )
        upload_id = cur.lastrowid
        print(f"[OK] Test insert: document_upload.id = {upload_id}")
        # Try UPDATE — should fail with trigger
        try:
            cur.execute(f"UPDATE document_upload SET type = 'click' WHERE id = {upload_id}")
            print("[FAIL] UPDATE succeeded — trigger NOT enforced!")
        except pymysql.err.OperationalError as e:
            if "E_AUDIT_IMMUTABLE" in str(e):
                print(f"[OK] UPDATE correctly rejected: {e.args[1][:80]}")
            else:
                print(f"[?] UPDATE failed (other reason): {e}")
        # Try DELETE — should also fail
        try:
            cur.execute(f"DELETE FROM document_upload WHERE id = {upload_id}")
            print("[FAIL] DELETE succeeded — trigger NOT enforced!")
        except pymysql.err.OperationalError as e:
            if "E_AUDIT_IMMUTABLE" in str(e):
                print(f"[OK] DELETE correctly rejected: {e.args[1][:80]}")
            else:
                print(f"[?] DELETE failed (other reason): {e}")
        # Cleanup
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        cur.execute(f"DELETE FROM document_upload WHERE id = {upload_id}")
        cur.execute(f"DELETE FROM document WHERE id = {doc_id}")
        cur.execute(f"DELETE FROM reviewer WHERE id = {reviewer_id}")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")
    except Exception as e:
        print(f"[ERR] Test setup failed: {e}")

print()
print("=" * 60)
print(f"FINAL: {len(tables)} tables | {fk_count} FKs | {trig_count} triggers | {check_count} CHECKs | {uk_count} UNIQUE | {idx_count} indexes")
print("=" * 60)

cur.close()
conn.close()
print("[OK] Done")
