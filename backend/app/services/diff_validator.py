import hashlib
import re
from dataclasses import dataclass


@dataclass
class DiffLine:
    line_number: int
    content: str
    kind: str  # "add" or "context"


HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def parse_unified_diff(patch: str) -> dict[int, DiffLine]:
    """Parse a GitHub unified diff patch into a mapping of target-file line_number -> DiffLine."""
    if not patch:
        return {}
    lines_map: dict[int, DiffLine] = {}
    new_line = 0
    in_hunk = False

    for raw in patch.splitlines():
        m = HUNK_RE.match(raw)
        if m:
            new_line = int(m.group(1))
            in_hunk = True
            continue
        if not in_hunk:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            lines_map[new_line] = DiffLine(line_number=new_line, content=raw[1:], kind="add")
            new_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            continue
        elif raw.startswith("\\"):
            continue
        else:
            content = raw[1:] if raw.startswith(" ") else raw
            lines_map[new_line] = DiffLine(line_number=new_line, content=content, kind="context")
            new_line += 1

    return lines_map


def validate_finding_against_diff(
    file_path: str,
    line_start: int,
    line_end: int,
    code_evidence: str,
    diff_index: dict[str, dict[int, DiffLine]],
    file_contents: dict[str, str],
) -> tuple[bool, int, int, str]:
    """
    Validate and ground finding line numbers and code evidence against actual PR diff or file lines.
    Never fabricates code; returns (verified, corrected_start, corrected_end, verified_evidence).
    """
    file_diff = diff_index.get(file_path, {})
    content_lines = file_contents.get(file_path, "").splitlines()

    if file_diff:
        if line_start in file_diff:
            end = line_end if line_end in file_diff and line_end >= line_start else line_start
            snippet = "\n".join(
                file_diff[ln].content for ln in range(line_start, end + 1) if ln in file_diff
            )
            return True, line_start, end, snippet or file_diff[line_start].content

        # Try matching code_evidence text in actual diff lines before rejecting
        needle = (code_evidence or "").strip().splitlines()[0].strip() if code_evidence else ""
        if needle and len(needle) >= 4:
            for ln, dl in file_diff.items():
                if needle in dl.content:
                    return True, ln, ln, dl.content

        # Anchor to nearest valid added line in the diff if line number drifted slightly
        added_lines = [ln for ln, dl in file_diff.items() if dl.kind == "add"]
        if added_lines:
            nearest = min(added_lines, key=lambda x: abs(x - line_start))
            return False, nearest, nearest, file_diff[nearest].content

    if content_lines and 1 <= line_start <= len(content_lines):
        end = min(max(line_end, line_start), len(content_lines))
        snippet = "\n".join(content_lines[line_start - 1 : end])
        return True, line_start, end, snippet

    return False, max(1, line_start), max(1, line_end), (code_evidence or "")[:500]


def finding_fingerprint(file_path: str, line_start: int, category: str, title: str) -> str:
    norm = f"{file_path}:{line_start // 3}:{category.lower()}:{title.lower()[:40]}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:32]
