"""Seed test data: reviewers (4 personas), risk types, a published playbook.

Idempotent: safe to call multiple times.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.enums import (
    AgentStepStatus,
    AuditTraceStatus,
    AuditTraceType,
    BatchStatus,
    DocumentStatus,
    PlaybookStatus,
    ReviewStatus,
    RiskItemStatus,
    Severity,
)
from ..domain.models import (
    AgentStep,
    AuditTrace,
    Batch,
    Citation,
    Clause,
    Document,
    ParseAttempt,
    Playbook,
    PlaybookVersion,
    Review,
    Reviewer,
    RiskItem,
    RiskType,
    Rule,
    RuleLogic,
    SignatureRecord,
)

logger = logging.getLogger(__name__)

DEFAULT_TENANT = "t_demo"


# ---------------------------------------------------------------------------
# Reviewers (4 personas for demo)
# ---------------------------------------------------------------------------

SEED_REVIEWERS = [
    {
        "id": 1001,
        "persona_role": "p_a",
        "display_name": "法务总监 / 张",
        "email": "zhang.director@corp.com",
        "role": "general_counsel",
        "tenant_id": DEFAULT_TENANT,
    },
    {
        "id": 1002,
        "persona_role": "p_b",
        "display_name": "一线法务 / 李",
        "email": "li.counsel@corp.com",
        "role": "senior_counsel",
        "tenant_id": DEFAULT_TENANT,
    },
    {
        "id": 1003,
        "persona_role": "p_c",
        "display_name": "业务 owner / 王",
        "email": "wang.owner@corp.com",
        "role": "business_owner",
        "tenant_id": DEFAULT_TENANT,
    },
    {
        "id": 1004,
        "persona_role": "p_d",
        "display_name": "合规 / 赵",
        "email": "zhao.compliance@corp.com",
        "role": "compliance_auditor",
        "tenant_id": DEFAULT_TENANT,
    },
]


# ---------------------------------------------------------------------------
# Risk types (10 common categories)
# ---------------------------------------------------------------------------

SEED_RISK_TYPES = [
    ("COMPENSATION_CAP", "赔偿上限", "Compensation Cap", "赔偿类"),
    ("LIABILITY_LIMIT", "责任限制", "Liability Limit", "责任类"),
    ("CONFIDENTIALITY", "保密条款", "Confidentiality", "保密类"),
    ("TERMINATION", "终止条款", "Termination", "期限类"),
    ("GOVERNING_LAW", "适用法律", "Governing Law", "程序类"),
    ("IP_RIGHTS", "知识产权", "IP Rights", "权属类"),
    ("DATA_PROTECTION", "数据保护", "Data Protection", "合规类"),
    ("FORCE_MAJEURE", "不可抗力", "Force Majeure", "风险类"),
    ("PAYMENT_TERM", "付款条款", "Payment Term", "财务类"),
    ("DISPUTE_RESOLUTION", "争议解决", "Dispute Resolution", "程序类"),
]


# ---------------------------------------------------------------------------
# Seed
# ---------------------------------------------------------------------------

async def seed(session: AsyncSession) -> None:
    """Insert seed data idempotently."""

    # --- Reviewers ---
    existing = (await session.execute(select(Reviewer.id))).scalars().first()
    if not existing:
        for r in SEED_REVIEWERS:
            session.add(Reviewer(**r))
        await session.flush()
        logger.info("seed: inserted %d reviewers", len(SEED_REVIEWERS))

    # --- Risk types ---
    rt_existing = (await session.execute(select(RiskType.code))).scalars().first()
    if not rt_existing:
        for idx, (code, cn, en, cat) in enumerate(SEED_RISK_TYPES):
            session.add(
                RiskType(
                    code=code,
                    name_cn=cn,
                    name_en=en,
                    category=cat,
                    display_order=idx,
                    is_system=True,
                )
            )
        await session.flush()
        logger.info("seed: inserted %d risk types", len(SEED_RISK_TYPES))

    # --- Demo playbook (MSA v3.2) ---
    pb = (
        await session.execute(
            select(Playbook).where(
                Playbook.tenant_id == DEFAULT_TENANT,
                Playbook.name == "本公司 MSA Playbook",
            )
        )
    ).scalar_one_or_none()

    if pb is None:
        pb = Playbook(
            name="本公司 MSA Playbook",
            description="主服务协议审核规则集",
            tenant_id=DEFAULT_TENANT,
            status=PlaybookStatus.PUBLISHED.value,
            hit_count=1280,
            last_hit_at=datetime.utcnow() - timedelta(hours=2),
            tags=json.dumps(["msa", "corporate"]),
            created_by=1001,
        )
        session.add(pb)
        await session.flush()

        version = PlaybookVersion(
            playbook_id=pb.id,
            version_no=3,
            change_note="新增保密期限规则；调整赔偿上限阈值",
            published_by=1001,
            published_at=datetime.utcnow() - timedelta(days=14),
            locked=True,
            snapshot_json={
                "rules": ["COMPENSATION_CAP", "LIABILITY_LIMIT", "CONFIDENTIALITY"],
            },
            tenant_id=DEFAULT_TENANT,
            created_by=1001,
        )
        session.add(version)
        await session.flush()
        pb.current_version_id = version.id
        await session.flush()

        # Rules + logic
        rt = (await session.execute(select(RiskType).where(RiskType.code == "COMPENSATION_CAP"))).scalar_one()
        for idx, (rule_code, title, sev, rt_code) in enumerate(
            [
                ("R-COMP-CAP-001", "赔偿上限规则", Severity.HIGH.value, "COMPENSATION_CAP"),
                ("R-LIAB-LIM-001", "责任限制规则", Severity.MEDIUM.value, "LIABILITY_LIMIT"),
                ("R-CONF-001", "保密期限规则", Severity.MEDIUM.value, "CONFIDENTIALITY"),
            ]
        ):
            rt_obj = (
                await session.execute(select(RiskType).where(RiskType.code == rt_code))
            ).scalar_one()
            rule = Rule(
                playbook_version_id=version.id,
                rule_code=rule_code,
                title=title,
                description=f"Demo rule for {title}",
                severity_default=sev,
                risk_type_id=rt_obj.id,
                logic_id=10_000 + idx,
                display_order=idx,
                is_active=True,
                tenant_id=DEFAULT_TENANT,
            )
            session.add(rule)
            await session.flush()
            session.add(
                RuleLogic(
                    rule_id=rule.id,
                    citations=json.dumps(
                        [
                            {
                                "ref_type": "playbook",
                                "ref_label": title,
                                "snippet": "Demo citation",
                            }
                        ]
                    ),
                    playbook_entry_ref=f"P-{idx + 1:02d}",
                    reasoning_path=json.dumps(
                        [
                            {"step_no": 1, "step_type": "clause_extract", "conclusion": "demo"},
                            {"step_no": 2, "step_type": "rule_compare", "conclusion": "demo"},
                        ]
                    ),
                    template_version="rule-logic-tpl-v2.4",
                    tenant_id=DEFAULT_TENANT,
                )
            )
        await session.flush()
        logger.info("seed: inserted demo playbook v%d", version.version_no)

    # --- One demo document + parse attempt + clauses ---
    doc = (
        await session.execute(
            select(Document).where(
                Document.tenant_id == DEFAULT_TENANT,
                Document.sha256 == "a" * 64,
            )
        )
    ).scalar_one_or_none()

    if doc is None:
        doc = Document(
            status=DocumentStatus.PARSED.value,
            sha256="a" * 64,
            original_filename="MSA_demo.docx",
            mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            byte_size=2_457_600,
            page_count=30,
            uploaded_by=1003,
            playbook_version_id=pb.current_version_id,
            confidence_avg=0.92,
            object_key="uploads/demo/msa.docx",
            language="zh-CN",
            opt_in_train=False,
            tenant_id=DEFAULT_TENANT,
        )
        session.add(doc)
        await session.flush()

        attempt = ParseAttempt(
            document_id=doc.id,
            attempt_no=1,
            step1_status="succeeded",
            step2_status="succeeded",
            step3_status="succeeded",
            step4_status="succeeded",
            step1_ms=8_400,
            step2_ms=2_100,
            step3_ms=3_600,
            step4_ms=900,
            total_ms=15_000,
            trigger_reason="initial",
            started_at=datetime.utcnow() - timedelta(hours=1),
            completed_at=datetime.utcnow() - timedelta(minutes=58),
            tenant_id=DEFAULT_TENANT,
        )
        session.add(attempt)
        await session.flush()

        for idx, (page, body) in enumerate(
            [
                (1, "本协议自双方签字之日起生效。"),
                (1, "服务方应承担专业责任。"),
                (7, "赔偿责任上限为 100 万元。"),
                (12, "保密期限为本协议终止后 3 年。"),
                (15, "适用中华人民共和国法律。"),
            ]
        ):
            session.add(
                Clause(
                    document_id=doc.id,
                    parse_attempt_id=attempt.id,
                    clause_index=idx + 1,
                    page_num=page,
                    offset_start=idx * 200,
                    offset_end=idx * 200 + 200,
                    text_excerpt=body,
                    confidence=0.95,
                    clause_type="body",
                    is_current=True,
                    risk_item_count=0,
                    tenant_id=DEFAULT_TENANT,
                )
            )
        await session.flush()
        logger.info("seed: inserted demo document %s", doc.id)

    # --- One demo batch ---
    batch_existing = (await session.execute(select(Batch.id))).scalars().first()
    if not batch_existing:
        session.add(
            Batch(
                batch_name="Q3 续约批次",
                owner_id=1003,
                total=10,
                completed=8,
                partial=1,
                failed=1,
                status=BatchStatus.ACTIVE.value,
                sla_deadline=datetime.utcnow() + timedelta(hours=6),
                started_at=datetime.utcnow() - timedelta(hours=1),
                tenant_id=DEFAULT_TENANT,
            )
        )
        await session.flush()
        logger.info("seed: inserted demo batch")

    await session.commit()
