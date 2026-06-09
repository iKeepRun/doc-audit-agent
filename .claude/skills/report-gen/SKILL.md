# report-gen

## Description

Generate formatted audit reports, SDD specifications, and compliance documents from existing review findings or doc layers.

## Trigger

Use when the user asks to generate, format, or produce an audit report, spec document, or compliance document.

## Instructions

1. Gather input from audit findings (e.g., `artifacts/reports/doc-review-*.md`, `artifacts/reports/arch-audit-*.md`) and/or source `docs/XX_*/index.md` plus nested documents
2. Read the master rules: `docs/00_setup/project_rules.md` (especially §4 output matrix and §7 naming rules)
3. For SDD spec generation: use the SPEC template (Goal / Background / Scope / Non-Scope / Requirements / Design / API Changes / Data Changes / Risks / Test Plan / Rollout) and save to `specs/active/SPEC-YYYYMMDD-name.md`
4. For audit reports: produce a comprehensive document with:
   - Executive summary
   - Findings by severity
   - Detailed analysis per finding
   - Recommendations with prioritization
   - Appendix with raw findings
5. Generate using code execution for structured output (Markdown, DOCX via `python-docx` if needed)
6. Save to `artifacts/reports/` with timestamped naming

## Output Format

Reports follow the format specified by the requesting audit skill (`doc-review` or `arch-audit`). Always include:
- Report ID
- Generation timestamp
- Scope (documents reviewed, specs covered, `docs/XX_*` layers involved)
- Summary statistics
- Detailed findings
- Actionable recommendations

## Tips

- Use `python-docx` for Word output, `pypdf` for PDF generation
- Use `xlsxwriter` for tabular reports
- Always include a machine-readable JSON summary alongside human-readable format
- For specs, follow the SDD template structure (no free-form prose)
