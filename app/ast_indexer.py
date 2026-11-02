"""Enterprise Polyglot AST Codemap Indexer & Scope-Limited Context Engine for AISDO.
Analyzes codebase abstract syntax trees (AST) and symbol structures across
PHP 8.5, Golang, TypeScript, Rust, and Python to produce lightweight symbol signatures,
enabling multi-thousand task projects without LLM context degradation.
"""
import ast
import os
import re
import json
import stat
from typing import Dict, Any, List, Optional


class ASTSymbolIndexer:
    """Parses Python, PHP, Go, TypeScript and Rust files to extract lightweight module signatures."""

    MAX_SOURCE_BYTES = 5_000_000
    MAX_FILES = 10_000
    MAX_TOTAL_SOURCE_BYTES = 100_000_000

    @staticmethod
    def _safe_workspace_path(workspace_path: str, relative_path: str) -> str:
        root = os.path.realpath(workspace_path)
        lexical = os.path.abspath(os.path.join(root, relative_path))
        try:
            if os.path.commonpath((root, lexical)) != root or lexical == root:
                raise ValueError("AST index path escapes the workspace")
        except ValueError as exc:
            raise ValueError("AST index path escapes the workspace") from exc

        current = root
        for component in os.path.relpath(lexical, root).split(os.sep):
            current = os.path.join(current, component)
            if os.path.islink(current):
                raise ValueError("AST index paths must not traverse workspace symlinks")
        target = os.path.realpath(lexical)
        try:
            contained = os.path.commonpath((root, target)) == root
        except ValueError:
            contained = False
        if not contained:
            raise ValueError("AST index path escapes the workspace")
        return target

    @classmethod
    def parse_file_symbols(cls, file_path: str, workspace_root: str) -> Dict[str, Any]:
        ext = os.path.splitext(file_path)[1].lower()
        try:
            # Resolve and open every parent component relative to a pinned
            # workspace directory; a concurrent symlink swap cannot redirect
            # the source read outside the project.
            from app.real_runner import real_runner
            source, _size = real_runner._read_scan_file(
                file_path, workspace_root=workspace_root
            )
        except (OSError, ValueError):
            return {}
        except Exception:
            return {}

        if ext == ".py":
            return cls._parse_python_symbols(source, file_path)
        elif ext == ".php":
            return cls._parse_php_symbols(source, file_path)
        elif ext == ".go":
            return cls._parse_go_symbols(source, file_path)
        elif ext in (".ts", ".js"):
            return cls._parse_ts_symbols(source, file_path)
        elif ext == ".rs":
            return cls._parse_rust_symbols(source, file_path)
        return {}

    @staticmethod
    def _parse_python_symbols(source: str, file_path: str) -> Dict[str, Any]:
        try:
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
                        methods.append(ASTSymbolIndexer._format_py_func(item))
                classes.append({
                    "name": node.name,
                    "docstring": cls_doc.split("\n")[0] if cls_doc else "",
                    "methods": methods
                })
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(ASTSymbolIndexer._format_py_func(node))

        return {
            "file": os.path.basename(file_path),
            "language": "python",
            "docstring": docstring.split("\n")[0] if docstring else "",
            "classes": classes,
            "functions": functions
        }

    @staticmethod
    def _format_py_func(func_node: Any) -> Dict[str, Any]:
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

    @staticmethod
    def _parse_php_symbols(source: str, file_path: str) -> Dict[str, Any]:
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        # Find classes, readonly classes, interfaces, enums
        class_matches = re.finditer(
            r"(?:(?:final|abstract|readonly)\s+)*(class|interface|enum|trait)\s+([A-Za-z0-9_]+)",
            source
        )
        for cm in class_matches:
            c_kind, c_name = cm.group(1), cm.group(2)
            classes.append({
                "name": f"{c_kind} {c_name}",
                "docstring": f"PHP 8.5 {c_kind}",
                "methods": []
            })

        # Find public methods and functions
        func_matches = re.finditer(
            r"(?:public\s+(?:static\s+)?(?:readonly\s+)?function\s+|function\s+)([A-Za-z0-9_]+)\s*\((.*?)\)(?:\s*:\s*([A-Za-z0-9_\\?|]+))?",
            source
        )
        for fm in func_matches:
            f_name, f_args, f_ret = fm.group(1), fm.group(2) or "", fm.group(3) or "void"
            if classes:
                classes[0]["methods"].append({
                    "name": f_name,
                    "is_async": False,
                    "args": [a.strip() for a in f_args.split(",") if a.strip()],
                    "returns": f_ret.strip(),
                    "summary": ""
                })
            else:
                functions.append({
                    "name": f_name,
                    "is_async": False,
                    "args": [a.strip() for a in f_args.split(",") if a.strip()],
                    "returns": f_ret.strip(),
                    "summary": ""
                })

        return {
            "file": os.path.basename(file_path),
            "language": "php",
            "docstring": "PHP 8.5 Source File",
            "classes": classes,
            "functions": functions
        }

    @staticmethod
    def _parse_go_symbols(source: str, file_path: str) -> Dict[str, Any]:
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        type_matches = re.finditer(r"type\s+([A-Za-z0-9_]+)\s+(struct|interface)", source)
        for tm in type_matches:
            t_name, t_kind = tm.group(1), tm.group(2)
            classes.append({
                "name": f"{t_name} ({t_kind})",
                "docstring": f"Go {t_kind}",
                "methods": []
            })

        func_matches = re.finditer(
            r"func\s+(?:\((?:[a-zA-Z0-9_\*\s]+)\)\s+)?([A-Za-z0-9_]+)\s*\((.*?)\)(?:\s*(?:\((.*?)\)|([A-Za-z0-9_\*]+)))?",
            source
        )
        for fm in func_matches:
            f_name, f_args = fm.group(1), fm.group(2) or ""
            f_ret = fm.group(3) or fm.group(4) or "()"
            functions.append({
                "name": f_name,
                "is_async": False,
                "args": [a.strip() for a in f_args.split(",") if a.strip()],
                "returns": f_ret.strip(),
                "summary": ""
            })

        return {
            "file": os.path.basename(file_path),
            "language": "go",
            "docstring": "Go Source File",
            "classes": classes,
            "functions": functions
        }

    @staticmethod
    def _parse_ts_symbols(source: str, file_path: str) -> Dict[str, Any]:
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        ts_classes = re.finditer(r"export\s+(?:default\s+)?(class|interface|type)\s+([A-Za-z0-9_]+)", source)
        for cm in ts_classes:
            c_kind, c_name = cm.group(1), cm.group(2)
            classes.append({
                "name": f"{c_kind} {c_name}",
                "docstring": f"TypeScript {c_kind}",
                "methods": []
            })

        ts_funcs = re.finditer(
            r"export\s+(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*\((.*?)\)(?:\s*:\s*([A-Za-z0-9_<>\[\]]+))?",
            source
        )
        for fm in ts_funcs:
            f_name, f_args, f_ret = fm.group(1), fm.group(2) or "", fm.group(3) or "any"
            functions.append({
                "name": f_name,
                "is_async": "async" in fm.group(0),
                "args": [a.strip() for a in f_args.split(",") if a.strip()],
                "returns": f_ret.strip(),
                "summary": ""
            })

        return {
            "file": os.path.basename(file_path),
            "language": "typescript",
            "docstring": "TypeScript Source File",
            "classes": classes,
            "functions": functions
        }

    @staticmethod
    def _parse_rust_symbols(source: str, file_path: str) -> Dict[str, Any]:
        classes: List[Dict[str, Any]] = []
        functions: List[Dict[str, Any]] = []

        structs = re.finditer(r"pub\s+(struct|enum|trait)\s+([A-Za-z0-9_]+)", source)
        for sm in structs:
            s_kind, s_name = sm.group(1), sm.group(2)
            classes.append({
                "name": f"{s_kind} {s_name}",
                "docstring": f"Rust {s_kind}",
                "methods": []
            })

        fns = re.finditer(r"pub\s+(?:async\s+)?fn\s+([A-Za-z0-9_]+)\s*\((.*?)\)(?:\s*->\s*([A-Za-z0-9_<>]+))?", source)
        for fm in fns:
            f_name, f_args, f_ret = fm.group(1), fm.group(2) or "", fm.group(3) or "()"
            functions.append({
                "name": f_name,
                "is_async": "async" in fm.group(0),
                "args": [a.strip() for a in f_args.split(",") if a.strip()],
                "returns": f_ret.strip(),
                "summary": ""
            })

        return {
            "file": os.path.basename(file_path),
            "language": "rust",
            "docstring": "Rust Source File",
            "classes": classes,
            "functions": functions
        }

    @classmethod
    def index_workspace(cls, workspace_path: str) -> Dict[str, Any]:
        """Scans workspace `src/`, `app/`, `internal/` across all polyglot languages."""
        scan_dirs = ["src", "app", "internal"]
        valid_exts = {".py", ".php", ".go", ".ts", ".js", ".rs"}

        index: Dict[str, Any] = {"modules": {}}
        workspace_root = os.path.realpath(workspace_path)
        files_scanned = 0
        bytes_scanned = 0
        entries_scanned = 0
        truncated = False
        from app.real_runner import real_runner
        max_tree_entries = 50_000
        for s_sub in scan_dirs:
            try:
                target_dir = cls._safe_workspace_path(workspace_root, s_sub)
            except ValueError:
                continue
            if not os.path.exists(target_dir):
                continue
            pending_dirs = [s_sub]
            while pending_dirs and not truncated:
                relative_root = pending_dirs.pop()
                directory_fd = None
                try:
                    directory_fd = real_runner._open_workspace_directory_fd(
                        workspace_root, relative_root
                    )
                    with os.scandir(directory_fd) as entries:
                        for entry in entries:
                            entries_scanned += 1
                            if entries_scanned > max_tree_entries:
                                truncated = True
                                break
                            try:
                                file_stat = entry.stat(follow_symlinks=False)
                            except OSError:
                                truncated = True
                                break
                            if stat.S_ISLNK(file_stat.st_mode):
                                continue
                            relative_entry = os.path.join(relative_root, entry.name)
                            if stat.S_ISDIR(file_stat.st_mode):
                                pending_dirs.append(relative_entry)
                                continue
                            ext = os.path.splitext(entry.name)[1].lower()
                            if (not stat.S_ISREG(file_stat.st_mode) or ext not in valid_exts
                                    or entry.name.startswith(("__", "."))):
                                continue
                            if (files_scanned >= cls.MAX_FILES
                                    or file_stat.st_size > cls.MAX_SOURCE_BYTES
                                    or bytes_scanned + file_stat.st_size > cls.MAX_TOTAL_SOURCE_BYTES):
                                truncated = True
                                break
                            files_scanned += 1
                            bytes_scanned += file_stat.st_size
                            fpath = os.path.join(workspace_root, relative_entry)
                            rel_from_sub = os.path.relpath(relative_entry, s_sub)
                            mod_short = os.path.splitext(rel_from_sub)[0].replace(os.sep, ".")
                            rel_from_ws = relative_entry
                            mod_full = os.path.splitext(rel_from_ws)[0].replace(os.sep, "/")
                            syms = cls.parse_file_symbols(fpath, workspace_root)
                            if syms:
                                index["modules"][mod_short] = syms
                                index["modules"][mod_full] = syms
                except (OSError, ValueError):
                    truncated = True
                finally:
                    if directory_fd is not None:
                        os.close(directory_fd)
            if truncated:
                break

        index["truncated"] = truncated

        # Write symbol map cache
        try:
            cls._safe_workspace_path(workspace_root, os.path.join("docs", "CODEMAPS"))
            cls._safe_workspace_path(workspace_root, os.path.join("docs", "CODEMAPS", "SYMBOLS.json"))
        except (OSError, ValueError):
            return index
        try:
            # Share the descriptor-relative, symlink-safe workspace writer so
            # a swapped docs/CODEMAPS directory cannot redirect this cache.
            from app.real_runner import real_runner
            cache_bytes = json.dumps(index, ensure_ascii=False, indent=2).encode("utf-8")
            real_runner._atomic_write_workspace_bytes_safely(
                workspace_root,
                os.path.join("docs", "CODEMAPS", "SYMBOLS.json"),
                cache_bytes,
                max_bytes=200_000_000,
            )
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

            lines.append(f"# --- Module: {mod_name} ({data.get('language', 'unknown')}) ---")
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
