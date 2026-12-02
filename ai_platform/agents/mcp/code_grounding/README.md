# Code Grounding MCP Server

Local Model Context Protocol (MCP) server implementing a 3-layer grounded verification system:

1. **AST Repo Map (`get_repo_ast_map`)** — Extracts exact classes, functions, and signatures from Python files.
2. **Live Library Introspection (`inspect_installed_api`)** — Returns exact `inspect.signature()` and docstrings for installed packages.
3. **Exact Symbol Search (`search_reference_code`)** — Fast regex search across local project or reference directories.
4. **Automated Test Execution Gate (`verify_test_case`)** — Runs generated `pytest` code against your project directory and returns `PASSED` or the exact failure traceback.

## Quick Setup

```bash
# 1. Unzip and enter the folder
cd code-grounding-mcp

# 2. (Recommended) Create and activate a virtual environment
python -m venv .venv
# macOS / Linux:
source .venv/bin/activate
# Windows (PowerShell):
# .venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt
```

## Connect to Cursor or Claude Desktop

- **Cursor**: Update the path in `.cursor/mcp.json` to your absolute path to `grounding_mcp.py` (and point `"command"` to your `.venv` Python binary if using a virtual environment). Keep `.cursorrules` in your project root.
- **Claude Desktop**: Merge `claude_desktop_config.example.json` into your `claude_desktop_config.json` with your absolute path to `grounding_mcp.py`, and keep `CLAUDE.md` in your project root.
