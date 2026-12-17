import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Any, Optional

import httpx

SECRET_PATTERNS = [
    ("AWS Access Key ID", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "critical"),
    ("GitHub Personal Access Token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"), "critical"),
    ("Private Key Block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "critical"),
    ("Slack Token / Webhook", re.compile(r"xox[baprs]-[0-9A-Za-z-]{10,}|https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+"), "high"),
    ("Hardcoded API Secret", re.compile(r"(?i)(?:api_key|secret_key|password|passwd|auth_token|private_key)\s*[:=]\s*['\"][A-Za-z0-9_\-+=/.]{12,}['\"]"), "high"),
]

OWASP_RULES = [
    (
        "DS-SQLI-001",
        "SQL Injection Risk",
        "A03:2021 Injection",
        "critical",
        re.compile(r"(?:execute|executemany|raw)\(\s*f?['\"].*(?:SELECT|INSERT|UPDATE|DELETE).*\{|\+\s*[a-zA-Z_][a-zA-Z0-9_]*", re.IGNORECASE),
        "Use parameterized SQL queries / bound parameters instead of string formatting or concatenation.",
    ),
    (
        "DS-CMDI-001",
        "Command Injection Risk",
        "A03:2021 Injection",
        "critical",
        re.compile(r"(?:subprocess\.(?:run|Popen|call|check_output)\([^\)]*shell\s*=\s*True|os\.system\(|child_process\.exec\()"),
        "Avoid shell=True or shell interpolation; pass argument arrays to subprocess/execFile.",
    ),
    (
        "DS-XSS-001",
        "Cross-Site Scripting (XSS) Sink",
        "A03:2021 Injection",
        "high",
        re.compile(r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\()"),
        "Sanitize untrusted HTML with DOMPurify or render escaped React text nodes.",
    ),
    (
        "DS-DESER-001",
        "Unsafe Deserialization",
        "A08:2021 Software and Data Integrity Failures",
        "high",
        re.compile(r"(?:pickle\.loads\(|yaml\.load\((?!.*Loader\s*=\s*yaml\.SafeLoader)|eval\(|exec\()"),
        "Use safe serialization (json.loads, yaml.safe_load) and avoid eval/exec on untrusted data.",
    ),
    (
        "DS-CRYPTO-001",
        "Weak Cryptographic Hash or TLS Verification Disabled",
        "A02:2021 Cryptographic Failures",
        "medium",
        re.compile(r"(?:hashlib\.(?:md5|sha1)\(|verify\s*=\s*False)"),
        "Use SHA-256/Argon2/bcrypt for cryptographic hashing and keep TLS certificate verification enabled.",
    ),
    (
        "DS-SSRF-001",
        "Potential Server-Side Request Forgery (SSRF)",
        "A10:2021 Server-Side Request Forgery",
        "high",
        re.compile(r"(?:requests\.(?:get|post)|httpx\.(?:get|post)|fetch\()\s*\(\s*(?:url|target|endpoint|req\.)"),
        "Validate and allowlist external hostnames and block link-local/private IP ranges before fetching.",
    ),
]


@dataclass
class DetectedVulnerability:
    scanner: str
    rule_id: str
    category: str
    owasp_category: str
    severity: str
    risk_score: float
    file_path: str
    line_number: int
    evidence: str
    remediation: str
    cve_id: Optional[str] = None


SEVERITY_SCORES = {"critical": 95.0, "high": 78.0, "medium": 52.0, "low": 25.0}


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    probs = [s.count(c) / len(s) for c in set(s)]
    return -sum(p * math.log2(p) for p in probs)


def scan_secrets(file_path: str, content: str) -> list[DetectedVulnerability]:
    findings: list[DetectedVulnerability] = []
    for idx, line in enumerate(content.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//")) and "BEGIN" not in stripped:
            continue
        for title, pattern, sev in SECRET_PATTERNS:
            if pattern.search(line):
                # Redact secret value in stored evidence
                redacted = re.sub(r"(['\"])[A-Za-z0-9_\-+=/.]{8,}(['\"])", r"\1[REDACTED]\2", stripped)
                findings.append(
                    DetectedVulnerability(
                        scanner="secret-scanner",
                        rule_id="DS-SEC-SECRET",
                        category=title,
                        owasp_category="A07:2021 Identification and Authentication Failures",
                        severity=sev,
                        risk_score=SEVERITY_SCORES[sev],
                        file_path=file_path,
                        line_number=idx,
                        evidence=redacted[:240],
                        remediation="Remove hardcoded credentials immediately, rotate exposed secrets, and load them via environment variables or a secret manager.",
                    )
                )
        # Check high-entropy assignments like TOKEN = "..."
        for m in re.finditer(r"(?i)(?:token|key|secret|pwd)\s*=\s*['\"]([A-Za-z0-9+/=_-]{24,})['\"]", line):
            val = m.group(1)
            if _shannon_entropy(val) >= 3.8 and "example" not in val.lower() and "replace" not in val.lower():
                findings.append(
                    DetectedVulnerability(
                        scanner="secret-scanner",
                        rule_id="DS-SEC-ENTROPY",
                        category="High-Entropy Hardcoded Token",
                        owasp_category="A02:2021 Cryptographic Failures",
                        severity="high",
                        risk_score=78.0,
                        file_path=file_path,
                        line_number=idx,
                        evidence=f"High-entropy string literal assigned on line {idx} (entropy={_shannon_entropy(val):.2f}).",
                        remediation="Move secret tokens to environment configuration and rotate the exposed credential.",
                    )
                )
    return findings


def scan_owasp_patterns(file_path: str, content: str) -> list[DetectedVulnerability]:
    findings: list[DetectedVulnerability] = []
    for idx, line in enumerate(content.splitlines(), start=1):
        for rule_id, category, owasp, sev, regex, remediation in OWASP_RULES:
            if regex.search(line):
                findings.append(
                    DetectedVulnerability(
                        scanner="owasp-sast",
                        rule_id=rule_id,
                        category=category,
                        owasp_category=owasp,
                        severity=sev,
                        risk_score=SEVERITY_SCORES[sev],
                        file_path=file_path,
                        line_number=idx,
                        evidence=line.strip()[:240],
                        remediation=remediation,
                    )
                )
    return findings


def run_bandit_on_python(file_path: str, content: str) -> list[DetectedVulnerability]:
    if not file_path.lower().endswith(".py"):
        return []
    findings: list[DetectedVulnerability] = []
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    try:
        proc = subprocess.run(
            ["bandit", "-f", "json", "-q", tmp_path],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.stdout:
            data = json.loads(proc.stdout)
            for item in data.get("results", []):
                sev = item.get("issue_severity", "MEDIUM").lower()
                if sev not in SEVERITY_SCORES:
                    sev = "medium"
                findings.append(
                    DetectedVulnerability(
                        scanner="bandit",
                        rule_id=item.get("test_id", "B000"),
                        category=item.get("test_name", "Python Security Issue"),
                        owasp_category="OWASP Top 10",
                        severity=sev,
                        risk_score=SEVERITY_SCORES[sev],
                        file_path=file_path,
                        line_number=int(item.get("line_number", 1)),
                        evidence=(item.get("code") or item.get("issue_text", ""))[:240],
                        remediation=item.get("issue_text", "Review Bandit security finding and apply safe API usage."),
                    )
                )
    except Exception:
        pass
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    return findings


def run_semgrep_if_available(files: dict[str, str]) -> list[DetectedVulnerability]:
    if not shutil.which("semgrep"):
        return []
    rules_path = os.path.join(os.path.dirname(__file__), "semgrep_rules.yml")
    config_arg = rules_path if os.path.exists(rules_path) else "auto"
    findings: list[DetectedVulnerability] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for rel_path, content in list(files.items())[:40]:
            safe_rel = rel_path.lstrip("/\\").replace("..", "_")
            target = os.path.join(tmpdir, safe_rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "w", encoding="utf-8", errors="ignore") as f:
                f.write(content)
        try:
            proc = subprocess.run(
                ["semgrep", "--config", config_arg, "--metrics=off", "--json", "--quiet", tmpdir],
                capture_output=True,
                text=True,
                timeout=12,
            )
            if proc.stdout:
                data = json.loads(proc.stdout)
                for res in data.get("results", []):
                    sev_raw = res.get("extra", {}).get("severity", "WARNING").upper()
                    sev = "high" if sev_raw == "ERROR" else ("medium" if sev_raw == "WARNING" else "low")
                    rel = os.path.relpath(res.get("path", ""), tmpdir).replace("\\", "/")
                    findings.append(
                        DetectedVulnerability(
                            scanner="semgrep",
                            rule_id=res.get("check_id", "semgrep-rule"),
                            category=res.get("extra", {}).get("message", "Semgrep Finding")[:120],
                            owasp_category="OWASP Top 10",
                            severity=sev,
                            risk_score=SEVERITY_SCORES[sev],
                            file_path=rel,
                            line_number=int(res.get("start", {}).get("line", 1)),
                            evidence=res.get("extra", {}).get("lines", "")[:240],
                            remediation=res.get("extra", {}).get("message", "Apply recommended security fix."),
                        )
                    )
        except Exception:
            pass
    return findings


def scan_files_security(files: dict[str, str]) -> list[DetectedVulnerability]:
    all_findings: list[DetectedVulnerability] = []
    seen: set[tuple[str, int, str]] = set()

    semgrep_results = run_semgrep_if_available(files)
    for item in semgrep_results:
        key = (item.file_path, item.line_number, item.rule_id)
        if key not in seen:
            seen.add(key)
            all_findings.append(item)

    for file_path, content in files.items():
        if not content:
            continue
        for item in scan_secrets(file_path, content) + scan_owasp_patterns(file_path, content) + run_bandit_on_python(file_path, content):
            key = (item.file_path, item.line_number, item.category)
            if key not in seen:
                seen.add(key)
                all_findings.append(item)
    return all_findings


def parse_dependencies_from_manifest(manifest_path: str, content: str) -> list[dict[str, str]]:
    deps: list[dict[str, str]] = []
    lower = manifest_path.lower()
    if lower.endswith("requirements.txt"):
        for line in content.splitlines():
            clean = line.strip().split("#")[0].strip()
            if not clean or clean.startswith("-"):
                continue
            m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(?:==|>=|<=|~=)?\s*([0-9][0-9A-Za-z.\-]*)?", clean)
            if m:
                deps.append(
                    {
                        "ecosystem": "PyPI",
                        "package_name": m.group(1),
                        "current_version": m.group(2) or "latest",
                        "manifest_path": manifest_path,
                    }
                )
    elif lower.endswith("package.json"):
        try:
            data = json.loads(content)
            for section in ("dependencies", "devDependencies"):
                for pkg, ver in (data.get(section) or {}).items():
                    clean_ver = re.sub(r"^[\^~>=<\s]+", "", str(ver))
                    deps.append(
                        {
                            "ecosystem": "npm",
                            "package_name": pkg,
                            "current_version": clean_ver or "latest",
                            "manifest_path": manifest_path,
                        }
                    )
        except Exception:
            pass
    return deps


def query_osv_vulnerabilities(dependencies: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Query OSV.dev batch API for real CVE/GHSA vulnerabilities in discovered packages."""
    queries = []
    indexed_deps = []
    for dep in dependencies[:60]:
        ver = dep.get("current_version", "")
        if not ver or ver == "latest":
            continue
        queries.append(
            {
                "package": {"name": dep["package_name"], "ecosystem": dep["ecosystem"]},
                "version": ver,
            }
        )
        indexed_deps.append(dep)

    if not queries:
        return []

    results: list[dict[str, Any]] = []
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post("https://api.osv.dev/v1/querybatch", json={"queries": queries})
            if resp.status_code != 200:
                return []
            payload = resp.json()
            for dep, res in zip(indexed_deps, payload.get("results", [])):
                vulns = res.get("vulns") or []
                results.append({**dep, "vulns": vulns})
    except Exception:
        return []
    return results


def build_cyclonedx_sbom(repo_full_name: str, dependencies: list[dict[str, Any]]) -> dict[str, Any]:
    components = []
    for dep in dependencies:
        eco = "pypi" if dep["ecosystem"].lower() == "pypi" else "npm"
        ver = dep.get("current_version", "unknown")
        components.append(
            {
                "type": "library",
                "name": dep["package_name"],
                "version": ver,
                "purl": f"pkg:{eco}/{dep['package_name']}@{ver}",
                "licenses": [{"license": {"name": dep.get("license_name")}}] if dep.get("license_name") else [],
            }
        )
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "metadata": {
            "component": {"type": "application", "name": repo_full_name},
            "tools": [{"vendor": "DiffSentry", "name": "DiffSentry Supply-Chain Scanner"}],
        },
        "components": components,
    }
