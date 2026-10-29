#!/usr/bin/env python3
"""STDIO Transport for AISDO Cognitive Memory MCP Server.

Usage in Claude Code, Cursor, Windsurf, or Antigravity:
{
  "mcpServers": {
    "aisdo-memory": {
      "command": "python",
      "args": ["/home/fox/orca/AISDO/mcp_stdio.py"]
    }
  }
}
"""
import sys
import os
import json

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.mcp_server import mcp_server


def main():
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            line_str = line.strip()
            if not line_str:
                continue

            req = json.loads(line_str)
            resp = mcp_server.handle_request(req)
            if resp:
                sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                sys.stdout.flush()
        except (KeyboardInterrupt, SystemExit):
            break
        except Exception as e:
            err_resp = {
                "jsonrpc": "2.0",
                "error": {"code": -32700, "message": f"Parse error: {str(e)}"}
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
