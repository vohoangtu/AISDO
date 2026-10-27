"""Enterprise AST Codemap Indexer & Scope-Limited Context Engine for AISDO.
Analyzes codebase abstract syntax trees (AST) to produce lightweight symbol signatures,
enabling multi-thousand task projects without LLM context degradation.
"""
import ast
import os
import json
from typing import Dict, Any, List, Optional


class ASTSymbolIndexer:
    """Parses Python source files using standard library `ast` to extract lightweight module signatures."""

    @staticmethod
    def parse_file_symbols(file_path: str) -> Dict[str, Any]:
        if not os.path.exists(file_path):
            return {}

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                source = f.read()
            tree = ast.parse(source, filename=file_path)
        except Exception:
            return {}

        docstring = ast.get_docstring(tree) or ""
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                cls_doc = ast.get_docstring(node) or ""
                methods: List[Dict[str, Any]] = []
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        methods.append(ASTSymbolIndexer._format_func_signature(item))
                classes.append({
                    "name": node.name,
                    "docstring": cls_doc.split("\n")[0] if cls_doc else "",
                    "methods": methods
                })
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(ASTSymbolIndexer._format_func_signature(node))

        return {
            "file": os.path.basename(file_path),
            "docstring": docstring.split("\n")[0] if docstring else "",
            "classes": classes,
            "functions": functions
        }

    @staticmethod
    def _format_func_signature(func_node: Any) -> Dict[str, Any]:
        name = func_node.name
        is_async = isinstance(func_node, ast.AsyncFunctionDef)
        args_list = []
        for a in func_node.args.args:
            arg_str = a.arg
            if a.annotation:
                try:
                    arg_str += f": {ast.unparse(a.annotation)}"
                except Exception:
                    pass
            args_list.append(arg_str)

        ret_type = "Any"
        if func_node.returns:
            try:
                ret_type = ast.unparse(func_node.returns)
            except Exception:
                pass

        doc = ast.get_docstring(func_node) or ""
        return {
            "name": name,
            "is_async": is_async,
            "args": args_list,
            "returns": ret_type,
            "summary": doc.split("\n")[0] if doc else ""
        }

    @classmethod
    def index_workspace(cls, workspace_path: str) -> Dict[str, Any]:
        """Scans workspace `src/` and generates an index of all symbol signatures."""
        src_dir = os.path.join(workspace_path, "src")
        if not os.path.exists(src_dir):
            return {"modules": {}}

        index: Dict[str, Any] = {"modules": {}}
        for root, _, files in os.walk(src_dir):
            for file in sorted(files):
                if file.endswith(".py") and not file.startswith("__"):
                    rel_path = os.path.relpath(os.path.join(root, file), src_dir)
                    mod_name = os.path.splitext(rel_path)[0].replace(os.sep, ".")
                    syms = cls.parse_file_symbols(os.path.join(root, file))
                    if syms:
                        index["modules"][mod_name] = syms

        # Write symbol map cache
        codemaps_dir = os.path.join(workspace_path, "docs", "CODEMAPS")
        os.makedirs(codemaps_dir, exist_ok=True)
        try:
            with open(os.path.join(codemaps_dir, "SYMBOLS.json"), "w", encoding="utf-8") as f:
                json.dump(index, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

        return index

    @classmethod
    def build_scope_context(
        cls,
        workspace_path: str,
        current_module: str,
        dependent_modules: Optional[List[str]] = None,
        max_chars: int = 3500
    ) -> str:
        """Constructs an ultralight symbol signature representation of dependent modules for LLM prompts."""
        idx = cls.index_workspace(workspace_path)
        modules = idx.get("modules", {})
        if not modules:
            return ""

        dep_set = set(dependent_modules or [])
        lines: List[str] = []

        for mod_name, data in modules.items():
            if mod_name == current_module:
                continue
            if dep_set and mod_name not in dep_set and not any(d in mod_name for d in dep_set):
                continue

            lines.append(f"# --- Module: src/{mod_name}.py ---")
            for c in data.get("classes", []):
                lines.append(f"class {c['name']}:")
                if c.get("docstring"):
                    lines.append(f'    """{c["docstring"]}"""')
                for m in c.get("methods", []):
                    prefix = "async def " if m.get("is_async") else "def "
                    args_s = ", ".join(m.get("args", []))
                    ret_s = m.get("returns", "Any")
                    lines.append(f"    {prefix}{m['name']}({args_s}) -> {ret_s}: ...")
            for f in data.get("functions", []):
                prefix = "async def " if f.get("is_async") else "def "
                args_s = ", ".join(f.get("args", []))
                ret_s = f.get("returns", "Any")
                lines.append(f"{prefix}{f['name']}({args_s}) -> {ret_s}: ...")
            lines.append("")

        res = "\n".join(lines).strip()
        if len(res) > max_chars:
            return res[:max_chars] + "\n# ... (truncated for token economy)"
        return res


ast_symbol_indexer = ASTSymbolIndexer()
