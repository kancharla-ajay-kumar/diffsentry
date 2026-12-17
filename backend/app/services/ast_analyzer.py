import hashlib
import re
from dataclasses import dataclass, field
from typing import Optional

import tree_sitter_javascript as tsjs
import tree_sitter_python as tspython
from tree_sitter import Language, Parser

PY_LANGUAGE = Language(tspython.language())
JS_LANGUAGE = Language(tsjs.language())


@dataclass
class CodeSymbol:
    name: str
    symbol_type: str  # function, class, method
    start_line: int
    end_line: int
    code: str


@dataclass
class FileAnalysisResult:
    file_path: str
    language: str
    loc: int
    complexity_score: float
    symbols: list[CodeSymbol] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    content_sha256: str = ""


def detect_language(file_path: str) -> str:
    lower = file_path.lower()
    if lower.endswith(".py"):
        return "python"
    if lower.endswith((".js", ".jsx", ".mjs", ".cjs")):
        return "javascript"
    if lower.endswith((".ts", ".tsx")):
        return "typescript"
    if lower.endswith(".go"):
        return "go"
    if lower.endswith(".java"):
        return "java"
    return "text"


def _walk_tree(node):
    yield node
    for child in node.children:
        yield from _walk_tree(child)


def analyze_source_code(file_path: str, content: str) -> FileAnalysisResult:
    lang = detect_language(file_path)
    lines = content.splitlines()
    loc = len([ln for ln in lines if ln.strip()])
    sha = hashlib.sha256(content.encode("utf-8", errors="ignore")).hexdigest()

    symbols: list[CodeSymbol] = []
    deps: set[str] = set()
    branch_nodes = 1

    if lang == "python":
        parser = Parser(PY_LANGUAGE)
        tree = parser.parse(content.encode("utf-8", errors="ignore"))
        src_bytes = content.encode("utf-8", errors="ignore")
        for node in _walk_tree(tree.root_node):
            if node.type in ("function_definition", "class_definition"):
                name_node = node.child_by_field_name("name")
                name = src_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8", errors="ignore") if name_node else "anonymous"
                sym_type = "class" if node.type == "class_definition" else "function"
                start_line = node.start_point[0] + 1
                end_line = node.end_point[0] + 1
                snippet = "\n".join(lines[start_line - 1 : min(end_line, start_line + 80)])
                symbols.append(CodeSymbol(name=name, symbol_type=sym_type, start_line=start_line, end_line=end_line, code=snippet))
            elif node.type in ("import_statement", "import_from_statement"):
                stmt = src_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")
                for mod in re.findall(r"(?:from|import)\s+([a-zA-Z0-9_\.]+)", stmt):
                    deps.add(mod)
            elif node.type in ("if_statement", "elif_clause", "for_statement", "while_statement", "except_clause", "boolean_operator", "conditional_expression"):
                branch_nodes += 1

    elif lang == "javascript":
        parser = Parser(JS_LANGUAGE)
        tree = parser.parse(content.encode("utf-8", errors="ignore"))
        src_bytes = content.encode("utf-8", errors="ignore")
        for node in _walk_tree(tree.root_node):
            if node.type in ("function_declaration", "class_declaration", "method_definition"):
                name_node = node.child_by_field_name("name")
                name = src_bytes[name_node.start_byte : name_node.end_byte].decode("utf-8", errors="ignore") if name_node else "anonymous"
                sym_type = "class" if node.type == "class_declaration" else "function"
                start_line = node.start_point[0] + 1
                end_line = node.end_point[0] + 1
                snippet = "\n".join(lines[start_line - 1 : min(end_line, start_line + 80)])
                symbols.append(CodeSymbol(name=name, symbol_type=sym_type, start_line=start_line, end_line=end_line, code=snippet))
            elif node.type == "import_statement":
                stmt = src_bytes[node.start_byte : node.end_byte].decode("utf-8", errors="ignore")
                m = re.search(r"from\s+['\"]([^'\"]+)['\"]", stmt)
                if m:
                    deps.add(m.group(1))
            elif node.type in ("if_statement", "for_statement", "while_statement", "catch_clause", "ternary_expression"):
                branch_nodes += 1
        for m in re.finditer(r"require\(['\"]([^'\"]+)['\"]\)", content):
            deps.add(m.group(1))
    else:
        for m in re.finditer(r"\b(?:if|else if|for|while|catch|case)\b", content):
            branch_nodes += 1
        for m in re.finditer(r"(?:import|from)\s+['\"]?([a-zA-Z0-9_\./-]+)", content):
            deps.add(m.group(1))

    return FileAnalysisResult(
        file_path=file_path,
        language=lang,
        loc=loc,
        complexity_score=float(round(branch_nodes, 2)),
        symbols=symbols,
        dependencies=sorted(deps),
        content_sha256=sha,
    )
