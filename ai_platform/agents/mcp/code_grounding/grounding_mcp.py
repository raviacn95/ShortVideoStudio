import ast
import importlib
import inspect
import os
import re
import subprocess
import tempfile
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("CodeGroundingEngine")


@mcp.tool()
def get_repo_ast_map(directory: str) -> str:
    """Extracts exact classes, functions, and signatures from all Python files in a directory."""
    summary = []
    root_path = Path(directory).expanduser().resolve()

    for py_file in root_path.rglob("*.py"):
        if any(part in py_file.parts for part in (".git", ".venv", "venv", "__pycache__")):
            continue
        try:
            tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"))
            rel = py_file.relative_to(root_path)
            items = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    items.append(f"  class {node.name}")
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = [a.arg for a in node.args.args]
                    items.append(f"  def {node.name}({', '.join(args)})")
            if items:
                summary.append(f"FILE: {rel}\n" + "\n".join(items))
        except SyntaxError:
            continue

    return "\n\n".join(summary) if summary else "No Python files parsed."


@mcp.tool()
def inspect_installed_api(dotted_path: str) -> str:
    """
    Returns the exact signature and docstring of an installed library symbol.
    Example: 'torch.nn.functional.scaled_dot_product_attention' or 'chromadb.PersistentClient'
    """
    try:
        parts = dotted_path.split(".")
        obj = None
        for i in range(len(parts), 0, -1):
            try:
                module = importlib.import_module(".".join(parts[:i]))
                obj = module
                for attr in parts[i:]:
                    obj = getattr(obj, attr)
                break
            except (ModuleNotFoundError, AttributeError):
                continue

        if obj is None:
            return f"Symbol '{dotted_path}' not found in current environment."

        sig = ""
        try:
            sig = str(inspect.signature(obj))
        except (ValueError, TypeError):
            sig = "(signature unavailable)"

        doc = inspect.getdoc(obj) or "No docstring available."
        return f"SYMBOL: {dotted_path}{sig}\n\nDOCSTRING:\n{doc[:1500]}"
    except Exception as e:
        return f"Inspection error: {e}"


@mcp.tool()
def search_reference_code(pattern: str, search_dir: str, max_hits: int = 15) -> str:
    """Fast exact regex search across your project or selective local reference repos."""
    hits = []
    regex = re.compile(pattern)
    root_path = Path(search_dir).expanduser().resolve()

    for file_path in root_path.rglob("*"):
        if not file_path.is_file() or ".git" in file_path.parts:
            continue
        if file_path.suffix not in {".py", ".ts", ".js", ".java", ".cpp", ".go", ".md"}:
            continue
        try:
            lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            for idx, line in enumerate(lines, start=1):
                if regex.search(line):
                    hits.append(f"{file_path}:{idx}: {line.strip()}")
                    if len(hits) >= max_hits:
                        return "\n".join(hits)
        except Exception:
            continue

    return "\n".join(hits) if hits else "No matches found."


@mcp.tool()
def verify_test_case(test_code: str, project_dir: str) -> str:
    """
    Executes generated pytest code against the actual project directory.
    Returns PASS or the exact failure traceback so the LLM must self-correct.
    """
    project_path = Path(project_dir).expanduser().resolve()
    with tempfile.NamedTemporaryFile(
        mode="w", suffix="_test.py", dir=project_path, delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(test_code)
        tmp_path = tmp.name

    try:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(project_path)
        result = subprocess.run(
            ["pytest", "-q", "--tb=short", tmp_path],
            cwd=project_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        status = "PASSED" if result.returncode == 0 else "FAILED"
        return f"STATUS: {status}\n\nSTDOUT:\n{result.stdout}\n\nSTDERR:\n{result.stderr}"
    except subprocess.TimeoutExpired:
        return "STATUS: FAILED (Test execution timed out after 30s)"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


if __name__ == "__main__":
    mcp.run()
