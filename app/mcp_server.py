"""Model Context Protocol (MCP) Server for AISDO Cognitive Memory & Living Spec Graph.

Implements standard MCP JSON-RPC 2.0 specification:
- initialize
- tools/list
- tools/call (aisdo_recall_memory, aisdo_retain_memory, aisdo_reflect_guidelines, aisdo_list_banks, aisdo_get_spec_invariants)

Compatible with Claude Code, Cursor, Windsurf, and Antigravity CLI.
"""
import json
from typing import Dict, Any, List, Optional

from app.memory_engine import cognitive_memory, MemoryType
from app.spec_graph import spec_graph_engine
from app.storage import project_storage


MCP_TOOLS = [
    {
        "name": "aisdo_recall_memory",
        "description": "Recalls long-term memories, design patterns, or past self-healing fixes from AISDO Cognitive Memory banks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search terms, module names, error messages, or tech stack keywords."
                },
                "bank_id": {
                    "type": "string",
                    "description": "Optional bank ID: 'dev_patterns', 'architecture', 'qa_guidelines', 'global'. Leave empty to search across all.",
                    "default": ""
                },
                "memory_type": {
                    "type": "string",
                    "description": "Optional type filter: 'WORLD_FACT', 'EXPERIENCE', 'OBSERVATION', 'MENTAL_MODEL'.",
                    "enum": ["WORLD_FACT", "EXPERIENCE", "OBSERVATION", "MENTAL_MODEL", ""]
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of memories to return.",
                    "default": 5
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "aisdo_reflect_guidelines",
        "description": "Synthesizes relevant architectural principles, QA requirements, and past bug-fix experiences into an actionable prompt guidance block.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The current task, bug, or topic you are working on."
                },
                "bank_id": {
                    "type": "string",
                    "description": "Target memory bank (e.g. 'dev_patterns', 'architecture', 'qa_guidelines', 'global').",
                    "default": "global"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum memories to synthesize.",
                    "default": 3
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "aisdo_retain_memory",
        "description": "Stores a new verified experience or design pattern in the specified non-private project's memory scope.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "The non-private project this memory belongs to. Project-scoped memories are not shared through MCP.",
                },
                "bank_id": {
                    "type": "string",
                    "description": "Target bank (e.g. 'dev_patterns', 'architecture', 'qa_guidelines').",
                    "default": "dev_patterns"
                },
                "memory_type": {
                    "type": "string",
                    "description": "Type: 'EXPERIENCE', 'WORLD_FACT', 'OBSERVATION', 'MENTAL_MODEL'.",
                    "default": "EXPERIENCE"
                },
                "title": {
                    "type": "string",
                    "description": "Short, descriptive title of the memory or fix."
                },
                "content": {
                    "type": "string",
                    "description": "Detailed explanation, root cause, code solution, or rule."
                },
                "tags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Keywords and categorization tags."
                }
            },
            "required": ["project_id", "title", "content"]
        }
    },
    {
        "name": "aisdo_list_banks",
        "description": "Lists all available memory banks in AISDO with statistics on active facts, experiences, and models.",
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "aisdo_get_spec_invariants",
        "description": "Retrieves the immutable architectural invariants (INV) and requirements (REQ) for a specific project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "The unique ID of the project in AISDO."
                }
            },
            "required": ["project_id"]
        }
    }
]


class MCPServer:
    """Dispatches JSON-RPC 2.0 messages for Model Context Protocol."""

    def handle_request(self, req: Dict[str, Any]) -> Dict[str, Any]:
        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params") or {}

        # 1. Initialize
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {"listChanged": False}
                    },
                    "serverInfo": {
                        "name": "aisdo-cognitive-memory",
                        "version": "3.0.0"
                    }
                }
            }

        # 2. Notifications (e.g. initialized)
        if method == "notifications/initialized":
            return {"jsonrpc": "2.0", "result": {}}

        # 3. Tools list
        if method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": MCP_TOOLS
                }
            }

        # 4. Tools call
        if method == "tools/call":
            tool_name = params.get("name")
            args = params.get("arguments") or {}
            try:
                res_text = self._execute_tool(tool_name, args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": res_text}
                        ]
                    }
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32603,
                        "message": f"Tool execution failed: {str(e)}"
                    }
                }

        # 5. Method not found
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Method '{method}' not found"
            }
        }

    def _execute_tool(self, tool_name: str, args: Dict[str, Any]) -> str:
        if tool_name == "aisdo_recall_memory":
            query = args.get("query", "")
            bank_id = args.get("bank_id") or None
            m_type = args.get("memory_type") or None
            limit = int(args.get("limit") or 5)
            memories = cognitive_memory.recall(
                bank_id=bank_id,
                query=query,
                memory_type=m_type,
                limit=limit,
                only_active=True,
                # MCP is consumed by external IDE agents. Keep this surface to
                # globally shareable memories; project-scoped content follows
                # the project's privacy policy and is never implicitly exposed.
                project_id="",
            )
            return json.dumps({"count": len(memories), "memories": memories}, ensure_ascii=False, indent=2)

        elif tool_name == "aisdo_reflect_guidelines":
            query = args.get("query", "")
            bank_id = args.get("bank_id") or "global"
            limit = int(args.get("limit") or 3)
            ref = cognitive_memory.reflect(
                bank_id=bank_id,
                query=query,
                limit=limit,
                project_id="",
            )
            return ref.get("text") or "Không tìm thấy kinh nghiệm hoặc quy chuẩn phù hợp trong ngân hàng ký ức."

        elif tool_name == "aisdo_retain_memory":
            proj_id = args.get("project_id", "")
            if proj_id and project_storage.get_project_privacy_mode(proj_id) is not False:
                raise PermissionError(
                    "MCP memory writes require a confirmed non-private project"
                )
            title = args.get("title", "")
            content = args.get("content", "")
            bank_id = args.get("bank_id", "dev_patterns")
            m_type = args.get("memory_type", "EXPERIENCE")
            tags = args.get("tags") or []
            mem = cognitive_memory.retain(
                bank_id=bank_id,
                memory_type=m_type,
                agent_role="MCP External Agent",
                title=title,
                content=content,
                tags=tags,
                confidence=1.0,
                project_id=proj_id,
            )
            return json.dumps({"status": "retained", "memory": mem}, ensure_ascii=False, indent=2)

        elif tool_name == "aisdo_list_banks":
            banks = cognitive_memory.list_banks(project_id="")
            return json.dumps({"banks": banks}, ensure_ascii=False, indent=2)

        elif tool_name == "aisdo_get_spec_invariants":
            proj_id = args.get("project_id", "")
            privacy_mode = project_storage.get_project_privacy_mode(proj_id)
            if privacy_mode is not False:
                raise PermissionError(
                    "MCP access to project invariants requires a confirmed non-private project"
                )
            graph = spec_graph_engine.build_project_spec_graph(proj_id)
            invs = [n for n in graph.get("nodes", []) if n.get("type") == "INV"]
            return json.dumps({"project_id": proj_id, "invariants": invs}, ensure_ascii=False, indent=2)

        else:
            raise ValueError(f"Unknown tool: '{tool_name}'")


mcp_server = MCPServer()
