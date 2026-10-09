#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AST-based static analyzer for detecting EventLoop-blocking synchronous calls
in asynchronous Python code (FastAPI/asyncio).
"""

import ast
import os
import sys
from pathlib import Path
from typing import List, Tuple

# Ensure utf-8 output on Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

class BlockingCallVisitor(ast.NodeVisitor):
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.async_func_depth = 0
        self.in_to_thread = False
        self.issues: List[Tuple[int, str, str, str]] = []  # (lineno, level, code_snip, description)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        self.async_func_depth += 1
        self.generic_visit(node)
        self.async_func_depth -= 1

    def visit_FunctionDef(self, node: ast.FunctionDef):
        # Normal def functions outside of async def don't block directly unless called by async
        prev_depth = self.async_func_depth
        self.async_func_depth = 0
        self.generic_visit(node)
        self.async_func_depth = prev_depth

    def visit_Call(self, node: ast.Call):
        # Check if inside asyncio.to_thread
        call_name = self._get_call_name(node)
        
        is_to_thread = (
            call_name == "asyncio.to_thread" or 
            call_name.endswith(".to_thread") or
            call_name == "run_in_executor" or
            call_name.endswith(".run_in_executor")
        )

        if is_to_thread:
            prev_to_thread = self.in_to_thread
            self.in_to_thread = True
            self.generic_visit(node)
            self.in_to_thread = prev_to_thread
            return

        if self.async_func_depth > 0 and not self.in_to_thread:
            # Check 1: time.sleep()
            if call_name == "time.sleep" or call_name == "sleep" and self._is_time_module_call(node):
                self.issues.append((
                    node.lineno,
                    "FATAL",
                    "time.sleep()",
                    "在 async 协程中直接调用同步 time.sleep()，会冻结整个主事件循环！必须使用 await asyncio.sleep()。"
                ))
            
            # Check 2: requests.* calls
            elif call_name.startswith("requests.") or call_name in ("requests.get", "requests.post", "requests.put", "requests.delete"):
                self.issues.append((
                    node.lineno,
                    "FATAL",
                    call_name,
                    "在 async 协程中直接调用同步 requests 网络库！必须使用 httpx.AsyncClient 或通过 asyncio.to_thread 卸载。"
                ))

            # Check 3: akshare calls
            elif call_name.startswith("ak.") or call_name.startswith("akshare."):
                self.issues.append((
                    node.lineno,
                    "FATAL",
                    call_name,
                    "在 async 协程中直接调用同步 akshare 爬虫！底层使用 requests，必须使用 await asyncio.wait_for(asyncio.to_thread(...), timeout=...) 卸载并加硬超时。"
                ))

            # Check 4: urllib calls
            elif call_name.startswith("urllib.request."):
                self.issues.append((
                    node.lineno,
                    "FATAL",
                    call_name,
                    "在 async 协程中直接调用同步 urllib 网络库！必须使用 httpx.AsyncClient 或 asyncio.to_thread 卸载。"
                ))

        self.generic_visit(node)

    def visit_For(self, node: ast.For):
        # Check for serial await inside for loop
        if self.async_func_depth > 0:
            for sub_node in ast.walk(node):
                if isinstance(sub_node, ast.Await) and sub_node != node:
                    self.issues.append((
                        node.lineno,
                        "WARN",
                        "for ... await",
                        "在 for 循环中串行 await 耗时 I/O 任务，可能导致串行耗时累加。建议评估改用 await asyncio.gather() 并发处理。"
                    ))
                    break
        self.generic_visit(node)

    def _get_call_name(self, node: ast.Call) -> str:
        if isinstance(node.func, ast.Name):
            return node.func.id
        elif isinstance(node.func, ast.Attribute):
            val_name = self._get_attr_chain(node.func.value)
            if val_name:
                return f"{val_name}.{node.func.attr}"
            return node.func.attr
        return ""

    def _get_attr_chain(self, node) -> str:
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            sub = self._get_attr_chain(node.value)
            return f"{sub}.{node.attr}" if sub else node.attr
        return ""

    def _is_time_module_call(self, node: ast.Call) -> bool:
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            return node.func.value.id == "time" and node.func.attr == "sleep"
        return False


def scan_file(filepath: Path) -> List[Tuple[int, str, str, str]]:
    try:
        content = filepath.read_text(encoding="utf-8", errors="ignore")
        tree = ast.parse(content, filename=str(filepath))
        visitor = BlockingCallVisitor(str(filepath))
        visitor.visit(tree)
        return visitor.issues
    except Exception as e:
        return [(0, "ERROR", "AST_PARSE", f"解析失败: {e}")]


def main():
    targets = sys.argv[1:] if len(sys.argv) > 1 else ["stock_api"]
    total_issues = 0
    fatal_issues = 0

    print("============================================================")
    print(" [*] FastAPI / AsyncIO EventLoop Blocking Call Scanner")
    print("============================================================")

    for target in targets:
        path = Path(target)
        if not path.exists():
            print(f"[!] Path not found: {target}")
            continue

        py_files = [path] if path.is_file() else list(path.glob("**/*.py"))

        for py_file in py_files:
            # Skip migrations, venv, tests
            if any(part in py_file.parts for part in (".venv", "env", "node_modules", ".git", "migrations")):
                continue
            
            issues = scan_file(py_file)
            if issues:
                rel_path = py_file.as_posix()
                for lineno, level, code_snip, desc in issues:
                    total_issues += 1
                    if level == "FATAL":
                        fatal_issues += 1
                        print(f"[FATAL] {rel_path}:{lineno} -> {code_snip}")
                        print(f"        └── {desc}")
                    elif level == "WARN":
                        # optional warning
                        pass

    print("============================================================")
    if fatal_issues == 0:
        print("[SUCCESS] All clear! No direct EventLoop-blocking calls detected in async def.")
        sys.exit(0)
    else:
        print(f"[FAILED] Detected {fatal_issues} fatal blocking issues! Please fix immediately.")
        sys.exit(1)


if __name__ == "__main__":
    main()
