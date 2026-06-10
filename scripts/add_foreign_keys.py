#!/usr/bin/env python3
"""Add missing FOREIGN KEY constraints to doc_audit_agent tables via ALTER TABLE."""
import pymysql

HOST = "127.0.0.1"
PORT = 3306
USER = "root"
PASSWORD = "123456"
DB = "doc_audit_agent"

# Each entry: (table, column, ref_table, ref_col, constraint_name)
# Order matters — referenced tables must have PK first (all do, we created in order)
FKS = [
    # Tier 2: T1 FKs to document
    ("document_upload", "document_id", "document", "id", "fk_du_document"),
    ("document_upload", "uploaded_by", "reviewer", "id", "fk_du_reviewer"),
    ("security_scan_report", "document_id", "document", "id", "fk_ssr_document"),
    ("parse_attempt", "document_id", "document", "id", "fk_pa_document"),
    ("clause", "document_id", "document", "id", "fk_cl_document"),
    ("clause", "parse_attempt_id", "parse_attempt", "id", "fk_cl_parse_attempt"),
    # Tier 2: T2
    ("playbook_version", "playbook_id", "playbook", "id", "fk_pv_playbook"),
    # Tier 3: T1
    ("review_queue", "batch_id", "batch", "id", "fk_rq_batch"),
    ("review_queue", "assigned_to", "reviewer", "id", "fk_rq_reviewer"),
    # Tier 3: T2
    ("rule", "playbook_version_id", "playbook_version", "id", "fk_ru_playbook_version"),
    ("rule", "risk_type_id", "risk_type", "id", "fk_ru_risk_type"),
    ("rule", "logic_id", "rule_logic", "id", "fk_ru_rule_logic"),
    # Tier 4: T3
    ("review", "document_id", "document", "id", "fk_re_document"),
    ("review", "playbook_version_id", "playbook_version", "id", "fk_re_playbook_version"),
    ("review", "current_reviewer_id", "reviewer", "id", "fk_re_current_reviewer"),
    # Tier 4: T2
    ("risk_item", "review_id", "review", "id", "fk_ri_review"),
    ("risk_item", "clause_id", "clause", "id", "fk_ri_clause"),
    ("risk_item", "rule_id", "rule", "id", "fk_ri_rule"),
    ("risk_item", "risk_type_id", "risk_type", "id", "fk_ri_risk_type"),
    ("risk_item", "reviewed_by", "reviewer", "id", "fk_ri_reviewer"),
    ("clause", "latest_risk_item_id", "risk_item", "id", "fk_cl_latest_risk_item"),
    # Tier 5: T2
    ("citation", "risk_item_id", "risk_item", "id", "fk_ci_risk_item"),
    ("citation", "clause_id", "clause", "id", "fk_ci_clause"),
    # Tier 5: T3
    ("audit_trace", "review_id", "review", "id", "fk_at_review"),
    ("review_action", "review_id", "review", "id", "fk_ra_review"),
    ("review_action", "risk_item_id", "risk_item", "id", "fk_ra_risk_item"),
    ("review_action", "reviewer_id", "reviewer", "id", "fk_ra_reviewer"),
    ("review_action", "reverted_from", "review_action", "id", "fk_ra_reverted_from"),
    ("signature_record", "review_id", "review", "id", "fk_sr_review"),
    ("signature_record", "reviewer_id", "reviewer", "id", "fk_sr_reviewer"),
    ("agent_step", "audit_trace_id", "audit_trace", "id", "fk_as_audit_trace"),
    # Tier 5: T1
    ("export_task", "document_id", "document", "id", "fk_et_document"),
    ("export_task", "requested_by", "reviewer", "id", "fk_et_requester"),
    ("batch", "owner_id", "reviewer", "id", "fk_ba_owner"),
    ("batch", "playbook_version_id", "playbook_version", "id", "fk_ba_playbook_version"),
    ("notification", "recipient_id", "reviewer", "id", "fk_no_recipient"),
    # Tier 2: T1 additional — document self-FKs
    ("document", "uploaded_by", "reviewer", "id", "fk_do_uploaded_by"),
    ("document", "playbook_version_id", "playbook_version", "id", "fk_do_playbook_version"),
    ("document", "opt_in_train_approver_id", "reviewer", "id", "fk_do_optin_approver"),
    # Tier 4: T3 — review self-references
    ("review", "id", "review", "id", "_skip_"),  # placeholder, skip
]

FKS = [fk for fk in FKS if fk[4] != "_skip_"]
print(f"[INFO] Will add {len(FKS)} foreign keys")

conn = pymysql.connect(
    host=HOST, port=PORT, user=USER, password=PASSWORD,
    autocommit=True, charset="utf8mb4",
)
conn.select_db(DB)
cur = conn.cursor()

ok = 0
err = 0
for table, col, ref_table, ref_col, name in FKS:
    sql = (
        f"ALTER TABLE `{table}` "
        f"ADD CONSTRAINT `{name}` FOREIGN KEY (`{col}`) "
        f"REFERENCES `{ref_table}` (`{ref_col}`) "
        f"ON DELETE RESTRICT ON UPDATE CASCADE"
    )
    try:
        cur.execute(sql)
        ok += 1
        print(f"[OK] {name}: {table}.{col} -> {ref_table}.{ref_col}")
    except pymysql.err.OperationalError as e:
        err += 1
        msg = str(e)[:120]
        print(f"[ERR] {name}: {msg}")

print()
print(f"Done: {ok} added, {err} errors")

# Verify
cur.execute(
    f"""SELECT COUNT(*) FROM information_schema.KEY_COLUMN_USAGE
       WHERE TABLE_SCHEMA = '{DB}' AND REFERENCED_TABLE_NAME IS NOT NULL"""
)
print(f"FK count now: {cur.fetchone()[0]}")

# List all FKs
cur.execute(
    f"""SELECT TABLE_NAME, CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
       FROM information_schema.KEY_COLUMN_USAGE
       WHERE TABLE_SCHEMA = '{DB}' AND REFERENCED_TABLE_NAME IS NOT NULL
       ORDER BY TABLE_NAME, CONSTRAINT_NAME"""
)
print()
print("All FKs:")
for r in cur.fetchall():
    print(f"  {r[0]}.{r[2]} --[{r[1]}]--> {r[3]}.{r[4]}")

cur.close()
conn.close()
