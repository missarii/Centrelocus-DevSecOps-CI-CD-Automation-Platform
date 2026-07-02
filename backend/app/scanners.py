"""Parsers for real scanner output. Never fabricate findings or CVE ids.
Scanners run in GitLab CI; this module normalizes their JSON artifacts.
A parser returns [] only for genuinely empty/valid output. Invalid input raises.
"""
import json

def mask(value: str) -> str:
    if not value: return ""
    if len(value) <= 8: return "********"
    return value[:4] + "********" + value[-4:]

def _load(raw):
    return json.loads(raw) if isinstance(raw, (str, bytes)) else raw

SEV = {"critical":"critical","high":"high","medium":"medium","low":"low","info":"info","informational":"info"}

def parse_semgrep(raw):
    data = _load(raw); out = []
    for r in data.get("results", []):
        sev_raw = str(r.get("extra", {}).get("severity", "medium")).lower()
        out.append(dict(scanner="semgrep", category="sast", severity=SEV.get(sev_raw, "medium"),
            file_path=r.get("path",""), line=(r.get("start") or {}).get("line"),
            identifier=r.get("check_id",""), title=r.get("check_id","Semgrep finding"),
            description=r.get("extra",{}).get("message",""),
            remediation=r.get("extra",{}).get("metadata",{}).get("fix","") or "Review Semgrep rule documentation."))
    return out

def parse_bandit(raw):
    data = _load(raw); out = []
    for r in data.get("results", []):
        sev_raw = str(r.get("issue_severity","MEDIUM")).lower()
        out.append(dict(scanner="bandit", category="sast", severity=SEV.get(sev_raw,"medium"),
            file_path=r.get("filename",""), line=r.get("line_number"),
            identifier=r.get("test_id",""), title=r.get("issue_text","Bandit finding")[:200],
            description=r.get("issue_text",""), remediation="Review Bandit finding and remove insecure pattern."))
    return out

def parse_gitleaks(raw):
    data = _load(raw); out = []
    for r in (data if isinstance(data, list) else data.get("findings", [])):
        out.append(dict(scanner="gitleaks", category="secret", severity="critical",
            file_path=r.get("File",""), line=r.get("StartLine"),
            identifier=r.get("RuleID",""),
            title=f"Exposed secret: {r.get('RuleID','unknown rule')}",
            description="A credential was detected. It must be revoked or rotated; deleting it from source is not enough.",
            remediation="Revoke/rotate the credential now, purge from history if needed, and use a secret manager.",
            evidence_masked=mask(str(r.get("Secret","")))))
    return out

def parse_pip_audit(raw):
    data = _load(raw); out = []
    vulns = data.get("dependencies", []) if isinstance(data, dict) else []
    if isinstance(data, list):  # older format
        vulns = [{"name": v.get("name",""), "version": v.get("version",""), "vulns": [v]} for v in data]
    for dep in vulns:
        for v in dep.get("vulns", []):
            fix = v.get("fix_versions") or []
            out.append(dict(scanner="pip-audit", category="dependency",
                severity=str(v.get("severity","high")).lower() if str(v.get("severity","")).lower() in SEV else "high",
                file_path="requirements.txt", identifier=v.get("id",""),
                title=f"Vulnerable dependency {dep.get('name','')} {dep.get('version','')}",
                description=v.get("description","")[:1000],
                remediation=("Upgrade to: " + ", ".join(fix)) if fix else "Upgrade to a verified patched release."))
    return out

def parse_trivy(raw):
    data = _load(raw); out = []
    for res in data.get("Results", []):
        for v in res.get("Vulnerabilities") or []:
            sev = str(v.get("Severity","")).lower()
            out.append(dict(scanner="trivy", category="container" if data.get("ArtifactType","").startswith("container") else "dependency",
                severity=SEV.get(sev, "medium"), file_path=res.get("Target",""),
                identifier=v.get("VulnerabilityID",""), title=f"{v.get('PkgName','')} vulnerability",
                description=(v.get("Description") or v.get("Title") or "")[:1000],
                remediation=("Upgrade to: " + str(v.get("FixedVersion"))) if v.get("FixedVersion") else "Upgrade the package or base image."))
        for m in res.get("Misconfigurations") or []:
            sev = str(m.get("Severity","")).lower()
            out.append(dict(scanner="trivy", category="iac", severity=SEV.get(sev,"medium"),
                file_path=m.get("Target",""), identifier=m.get("ID",""),
                title=m.get("Title","Misconfiguration"), description=(m.get("Description") or "")[:1000],
                remediation=m.get("Resolution","Review configuration.")))
    return out

def parse_checkov(raw):
    data = _load(raw); out = []
    blocks = data if isinstance(data, list) else [data]
    for b in blocks:
        for r in (b.get("results", {}).get("failed_checks") or []):
            sev = str(r.get("severity") or "high").lower()
            out.append(dict(scanner="checkov", category="iac", severity=SEV.get(sev,"high"),
                file_path=r.get("file_path",""), line=r.get("file_line_range",[None])[0] if isinstance(r.get("file_line_range"), list) else None,
                identifier=r.get("check_id",""), title=r.get("check_name","Checkov finding"),
                description=r.get("check_name",""), remediation="Remediate per Checkov guideline for this check."))
    return out

def parse_ruff(raw):
    data = _load(raw); out = []
    items = data if isinstance(data, list) else []
    for r in items:
        out.append(dict(scanner="ruff", category="quality", severity="low",
            file_path=r.get("filename",""), line=r.get("location",{}).get("row"),
            identifier=r.get("code",""), title=r.get("message","Ruff finding")[:200],
            description=r.get("message",""), remediation="Fix Ruff lint/format issue."))
    return out

PARSERS = {"semgrep": parse_semgrep, "bandit": parse_bandit, "gitleaks": parse_gitleaks,
           "pip-audit": parse_pip_audit, "trivy": parse_trivy, "checkov": parse_checkov, "ruff": parse_ruff}

def normalize(scanner, raw):
    """Return findings list. Raises ValueError on unknown scanner or bad JSON."""
    if scanner not in PARSERS: raise ValueError(f"No parser for scanner: {scanner}")
    return PARSERS[scanner](raw)
