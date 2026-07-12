#!/usr/bin/env python3
"""
MCP Server Bridge — Model Context Protocol Integration
======================================================

Implements the MCP pattern:
  AI hỏi khả năng → MCP trả tool → AI chọn tool → server thực thi → trả kết quả

Supports:
  - Capability discovery (AI asks what tools are available)
  - Tool selection (AI chooses the right tool)
  - Server execution (server runs the tool)
  - Result delivery (structured results back to AI)
  - Multi-server orchestration
"""

import asyncio
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class ToolStatus(str, Enum):
    """Status of a tool execution."""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


@dataclass
class MCPTool:
    """A tool exposed by an MCP server."""
    name: str
    description: str
    input_schema: Dict[str, Any]
    server_name: str = ""
    examples: List[str] = field(default_factory=list)
    category: str = "general"


@dataclass
class MCPServer:
    """An MCP server with its capabilities."""
    name: str
    description: str = ""
    tools: List[MCPTool] = field(default_factory=list)
    resources: List[str] = field(default_factory=list)
    endpoint: str = ""
    status: str = "disconnected"
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ToolExecution:
    """Result of a tool execution."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    tool_name: str = ""
    server_name: str = ""
    arguments: Dict[str, Any] = field(default_factory=dict)
    result: Any = None
    status: ToolStatus = ToolStatus.IDLE
    error: Optional[str] = None
    latency_sec: float = 0.0
    timestamp: float = field(default_factory=time.time)


# ============================================================================
# Tool Registry — Capability Discovery
# ============================================================================

class MCPToolRegistry:
    """
    Registry of all available MCP tools across servers.
    Supports capability discovery: AI hỏi khả năng → MCP trả tool.
    """

    def __init__(self):
        self.servers: Dict[str, MCPServer] = {}
        self._tools_by_name: Dict[str, MCPTool] = {}

    def register_server(self, server: MCPServer):
        """Register an MCP server with its tools."""
        self.servers[server.name] = server
        for tool in server.tools:
            tool.server_name = server.name
            self._tools_by_name[tool.name] = tool
        logger.info(f"Registered server '{server.name}' with {len(server.tools)} tools")

    def register_tool(self, server_name: str, tool: MCPTool):
        """Register a single tool to a server."""
        if server_name not in self.servers:
            self.servers[server_name] = MCPServer(name=server_name)
        tool.server_name = server_name
        self.servers[server_name].tools.append(tool)
        self._tools_by_name[tool.name] = tool

    def get_tool(self, name: str) -> Optional[MCPTool]:
        """Get a tool by name."""
        return self._tools_by_name.get(name)

    def get_server(self, name: str) -> Optional[MCPServer]:
        """Get a server by name."""
        return self.servers.get(name)

    def list_servers(self) -> List[str]:
        """List all registered server names."""
        return list(self.servers.keys())

    def list_tools(self, server_name: Optional[str] = None) -> List[MCPTool]:
        """List tools, optionally filtered by server."""
        if server_name:
            server = self.servers.get(server_name)
            return server.tools if server else []
        return list(self._tools_by_name.values())

    def discover_capabilities(self, query: str) -> List[MCPTool]:
        """
        Discover tools relevant to a query.
        AI hỏi khả năng → MCP trả tool phù hợp.
        """
        query_lower = query.lower()
        scored: List[Tuple[float, MCPTool]] = []

        for tool in self._tools_by_name.values():
            score = 0.0
            # Check name match
            if query_lower in tool.name.lower():
                score += 0.5
            # Check description match
            if query_lower in tool.description.lower():
                score += 0.3
            # Check example match
            for example in tool.examples:
                if query_lower in example.lower():
                    score += 0.2
                    break
            if score > 0:
                scored.append((score, tool))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [tool for _, tool in scored[:10]]

    def get_tools_by_category(self, category: str) -> List[MCPTool]:
        """Get tools by category."""
        return [t for t in self._tools_by_name.values() if t.category == category]

    def get_capabilities_summary(self) -> str:
        """Get a human-readable summary of all capabilities."""
        lines = ["Available MCP Servers and Tools:"]
        for server_name, server in self.servers.items():
            lines.append(f"\n  📦 {server_name}: {server.description}")
            for tool in server.tools:
                lines.append(f"    🔧 {tool.name}: {tool.description}")
        return "\n".join(lines)


# ============================================================================
# Local Tool Executor
# ============================================================================

class LocalToolExecutor:
    """
    Executes tools locally using Python functions.
    Acts as a bridge between MCP tool definitions and actual implementation.
    """

    def __init__(self):
        self._handlers: Dict[str, Callable] = {}

    def register_handler(self, tool_name: str, handler: Callable):
        """Register a handler function for a tool."""
        self._handlers[tool_name] = handler

    async def execute(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        timeout: float = 30.0,
    ) -> ToolExecution:
        """Execute a tool with the given arguments."""
        execution = ToolExecution(
            tool_name=tool_name,
            arguments=arguments,
            status=ToolStatus.RUNNING,
        )
        start = time.time()

        try:
            handler = self._handlers.get(tool_name)
            if handler is None:
                raise ValueError(f"No handler registered for tool: {tool_name}")

            # Support both sync and async handlers
            if asyncio.iscoroutinefunction(handler):
                result = await asyncio.wait_for(handler(**arguments), timeout=timeout)
            else:
                result = await asyncio.wait_for(
                    asyncio.to_thread(handler, **arguments),
                    timeout=timeout,
                )

            execution.result = result
            execution.status = ToolStatus.COMPLETED

        except asyncio.TimeoutError:
            execution.status = ToolStatus.TIMEOUT
            execution.error = f"Tool execution timed out after {timeout}s"
        except Exception as e:
            execution.status = ToolStatus.FAILED
            execution.error = str(e)

        execution.latency_sec = round(time.time() - start, 2)
        return execution

    def list_handlers(self) -> List[str]:
        """List all registered handlers."""
        return list(self._handlers.keys())


# ============================================================================
# AI Tool Selection
# ============================================================================

class AIToolSelector:
    """
    AI-powered tool selection.
    AI chọn tool dựa trên mô tả capabilities và yêu cầu.
    """

    def __init__(self, router=None):
        self.router = router

    async def select_tool(
        self,
        query: str,
        available_tools: List[MCPTool],
        max_tools: int = 3,
    ) -> List[Tuple[MCPTool, Dict[str, Any]]]:
        """
        Select the best tools for a query and generate arguments.
        Returns list of (tool, arguments) tuples.
        """
        if not available_tools:
            return []

        if not self.router:
            # Fallback: simple heuristic selection
            return self._heuristic_select(query, available_tools, max_tools)

        # Build tool descriptions for LLM
        tools_desc = []
        for i, tool in enumerate(available_tools):
            tools_desc.append(
                f"{i+1}. {tool.name} (server: {tool.server_name})\n"
                f"   Description: {tool.description}\n"
                f"   Schema: {json.dumps(tool.input_schema, ensure_ascii=False)[:200]}"
            )

        prompt = f"""Given the user query, select the most appropriate tools and generate arguments.

Available Tools:
{chr(10).join(tools_desc)}

User Query: {query}

Return ONLY a JSON array of objects, each with:
  - "tool_name": string (exact tool name)
  - "arguments": object (key-value pairs matching tool schema)
  - "reason": string (brief explanation)

Example: [{{"tool_name": "web_search", "arguments": {{"query": "AI trends 2025"}}, "reason": "Search for recent information"}}]
"""

        try:
            result = await self.router.generate(
                prompt=prompt,
                model="qwen2.5:7b",
                system_prompt="You are a tool selection expert. Return only valid JSON arrays.",
            )
            text = result.get("text", "").strip()
            import re
            json_match = re.search(r'\[.*?\]', text, re.DOTALL)
            if json_match:
                selections = json.loads(json_match.group())
                selected: List[Tuple[MCPTool, Dict[str, Any]]] = []
                for sel in selections[:max_tools]:
                    tool_name = sel.get("tool_name", "")
                    tool = next((t for t in available_tools if t.name == tool_name), None)
                    if tool:
                        args = sel.get("arguments", {})
                        selected.append((tool, args))
                return selected
        except Exception as e:
            logger.warning(f"LLM tool selection failed: {e}")

        return self._heuristic_select(query, available_tools, max_tools)

    def _heuristic_select(
        self,
        query: str,
        available_tools: List[MCPTool],
        max_tools: int,
    ) -> List[Tuple[MCPTool, Dict[str, Any]]]:
        """Heuristic tool selection when LLM is unavailable."""
        query_lower = query.lower()
        scored = []

        for tool in available_tools:
            score = 0.0
            # Check if query words appear in tool name/description
            for word in query_lower.split():
                if word in tool.name.lower():
                    score += 1.0
                if word in tool.description.lower():
                    score += 0.5
            if score > 0:
                scored.append((score, tool))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [(tool, {}) for _, tool in scored[:max_tools]]


# ============================================================================
# MCP Bridge — Main Orchestrator
# ============================================================================

class MCPBridge:
    """
    Main MCP Bridge that integrates AI with MCP tools.
    
    Flow: AI hỏi khả năng → MCP trả tool → AI chọn tool → server thực thi → trả kết quả
    
    Usage:
        bridge = MCPBridge()
        await bridge.initialize()
        result = await bridge.process("Search the web for AI trends")
    """

    def __init__(self, router=None):
        self.registry = MCPToolRegistry()
        self.executor = LocalToolExecutor()
        self.selector = AIToolSelector(router)
        self.router = router
        self._initialized = False
        self._execution_history: List[ToolExecution] = []

    async def initialize(self):
        """Initialize the bridge with built-in tools."""
        if self._initialized:
            return

        # Register built-in tools
        await self._register_builtin_tools()
        self._initialized = True
        logger.info("MCP Bridge initialized with built-in tools")

    async def _register_builtin_tools(self):
        """Register built-in tool definitions and handlers."""
        # Search server
        search_server = MCPServer(
            name="search",
            description="Web search and information retrieval",
        )

        search_server.tools.append(MCPTool(
            name="web_search",
            description="Search the web for information on a topic",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
            examples=["web_search query='latest AI developments'"],
            category="search",
        ))

        search_server.tools.append(MCPTool(
            name="fetch_url",
            description="Fetch content from a URL",
            input_schema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to fetch"},
                },
                "required": ["url"],
            },
            examples=["fetch_url url='https://example.com'"],
            category="search",
        ))

        self.registry.register_server(search_server)

        # Knowledge server
        knowledge_server = MCPServer(
            name="knowledge",
            description="Knowledge base and memory operations",
        )

        knowledge_server.tools.append(MCPTool(
            name="query_knowledge_base",
            description="Query the knowledge base for stored information",
            input_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Query string"},
                    "top_k": {"type": "integer", "default": 3},
                },
                "required": ["query"],
            },
            category="knowledge",
        ))

        knowledge_server.tools.append(MCPTool(
            name="store_memory",
            description="Store information in long-term memory",
            input_schema={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Memory key"},
                    "value": {"type": "string", "description": "Memory value"},
                },
                "required": ["key", "value"],
            },
            category="knowledge",
        ))

        self.registry.register_server(knowledge_server)

        # Content server
        content_server = MCPServer(
            name="content",
            description="Content creation and manipulation",
        )

        content_server.tools.append(MCPTool(
            name="generate_image",
            description="Generate an image from a text description",
            input_schema={
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "description": "Image description"},
                    "size": {"type": "string", "default": "1024x1024"},
                },
                "required": ["prompt"],
            },
            category="content",
        ))

        content_server.tools.append(MCPTool(
            name="analyze_sentiment",
            description="Analyze the sentiment of text",
            input_schema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to analyze"},
                },
                "required": ["text"],
            },
            category="content",
        ))

        self.registry.register_server(content_server)

        # System server
        system_server = MCPServer(
            name="system",
            description="System operations and monitoring",
        )

        system_server.tools.append(MCPTool(
            name="run_command",
            description="Execute a system command (with approval)",
            input_schema={
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Command to execute"},
                    "timeout": {"type": "integer", "default": 30},
                },
                "required": ["command"],
            },
            category="system",
        ))

        system_server.tools.append(MCPTool(
            name="check_health",
            description="Check system health status",
            input_schema={
                "type": "object",
                "properties": {},
            },
            category="system",
        ))

        self.registry.register_server(system_server)

        # Register mock handlers
        self.executor.register_handler("web_search", self._mock_web_search)
        self.executor.register_handler("fetch_url", self._mock_fetch_url)
        self.executor.register_handler("query_knowledge_base", self._mock_query_kb)
        self.executor.register_handler("store_memory", self._mock_store_memory)
        self.executor.register_handler("generate_image", self._mock_generate_image)
        self.executor.register_handler("analyze_sentiment", self._mock_analyze_sentiment)
        self.executor.register_handler("run_command", self._mock_run_command)
        self.executor.register_handler("check_health", self._mock_check_health)

    async def _mock_web_search(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """Mock web search."""
        return {
            "results": [
                {"title": f"Result about {query}", "url": f"https://example.com/result{i}", "snippet": f"Information about {query} - result {i}"}
                for i in range(min(max_results, 3))
            ],
            "total_results": min(max_results, 3),
            "query": query,
        }

    async def _mock_fetch_url(self, url: str) -> Dict[str, Any]:
        """Mock URL fetch."""
        return {"url": url, "content": f"Fetched content from {url}...", "status_code": 200}

    async def _mock_query_kb(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        """Mock knowledge base query."""
        return {"results": [{"text": f"Knowledge about {query}", "score": 0.95}], "query": query}

    async def _mock_store_memory(self, key: str, value: str) -> Dict[str, Any]:
        """Mock memory storage."""
        return {"stored": True, "key": key, "timestamp": time.time()}

    async def _mock_generate_image(self, prompt: str, size: str = "1024x1024") -> Dict[str, Any]:
        """Mock image generation."""
        return {"url": f"https://example.com/generated/{prompt[:10]}.png", "prompt": prompt, "size": size}

    async def _mock_analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Mock sentiment analysis."""
        positive_words = ["good", "great", "excellent", "amazing", "love", "wonderful"]
        negative_words = ["bad", "terrible", "awful", "hate", "horrible", "worst"]
        text_lower = text.lower()
        pos_count = sum(1 for w in positive_words if w in text_lower)
        neg_count = sum(1 for w in negative_words if w in text_lower)
        if pos_count > neg_count:
            sentiment = "positive"
        elif neg_count > pos_count:
            sentiment = "negative"
        else:
            sentiment = "neutral"
        return {"sentiment": sentiment, "score": 0.5, "text": text[:100]}

    async def _mock_run_command(self, command: str, timeout: int = 30) -> Dict[str, Any]:
        """Mock command execution."""
        return {"stdout": f"Executed: {command}", "stderr": "", "exit_code": 0, "simulated": True}

    async def _mock_check_health(self) -> Dict[str, Any]:
        """Mock health check."""
        return {"status": "healthy", "uptime": 3600, "services": {"api": "up", "database": "up"}}

    async def discover_tools(self, query: str) -> List[MCPTool]:
        """
        Step 1: AI hỏi khả năng → MCP trả tool.
        Discover available tools relevant to the query.
        """
        return self.registry.discover_capabilities(query)

    async def select_and_execute(
        self,
        query: str,
        available_tools: List[MCPTool],
    ) -> List[ToolExecution]:
        """
        Steps 2-4: AI chọn tool → server thực thi → trả kết quả.
        """
        selections = await self.selector.select_tool(query, available_tools)
        executions = []

        for tool, args in selections:
            execution = await self.executor.execute(tool.name, args)
            executions.append(execution)
            self._execution_history.append(execution)

        return executions

    async def process(
        self,
        query: str,
        auto_execute: bool = True,
    ) -> Dict[str, Any]:
        """
        Full MCP pipeline: discover → select → execute → return.
        
        Args:
            query: User's request
            auto_execute: If True, automatically execute selected tools
            
        Returns:
            Dict with discovered tools, selected tools, execution results
        """
        await self.initialize()

        # Step 1: Discover capabilities
        relevant_tools = self.registry.discover_capabilities(query)
        logger.info(f"[MCP] Discovered {len(relevant_tools)} relevant tools for: {query[:60]}")

        if not auto_execute or not relevant_tools:
            return {
                "query": query,
                "discovered_tools": [t.name for t in relevant_tools],
                "tool_details": [
                    {"name": t.name, "description": t.description, "schema": t.input_schema}
                    for t in relevant_tools
                ],
                "executions": [],
                "auto_executed": False,
            }

        # Step 2-4: Select and execute
        executions = await self.select_and_execute(query, relevant_tools)
        results = []
        for exec_ in executions:
            results.append({
                "tool": exec_.tool_name,
                "status": exec_.status.value,
                "result": exec_.result,
                "latency_sec": exec_.latency_sec,
                "error": exec_.error,
            })

        return {
            "query": query,
            "discovered_tools": [t.name for t in relevant_tools],
            "executions": results,
            "auto_executed": True,
            "summary": self._summarize_executions(executions),
        }

    def _summarize_executions(self, executions: List[ToolExecution]) -> str:
        """Summarize execution results."""
        parts = []
        for exec_ in executions:
            status_emoji = {
                ToolStatus.COMPLETED: "✅",
                ToolStatus.FAILED: "❌",
                ToolStatus.TIMEOUT: "⏰",
            }.get(exec_.status, "❓")
            parts.append(f"{status_emoji} {exec_.tool_name}: {exec_.status.value} ({exec_.latency_sec:.1f}s)")
        return "\n".join(parts)

    def get_execution_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent execution history."""
        recent = self._execution_history[-limit:]
        return [
            {
                "id": e.id,
                "tool": e.tool_name,
                "status": e.status.value,
                "latency_sec": e.latency_sec,
                "error": e.error,
                "timestamp": e.timestamp,
            }
            for e in recent
        ]

    def get_capabilities_summary(self) -> str:
        """Get human-readable capabilities summary."""
        return self.registry.get_capabilities_summary()

    async def close(self):
        """Clean up resources."""
        self._execution_history.clear()


# ============================================================================
# Convenience API
# ============================================================================

_default_bridge: Optional[MCPBridge] = None


def get_mcp_bridge(router=None) -> MCPBridge:
    """Get singleton MCP bridge instance."""
    global _default_bridge
    if _default_bridge is None:
        _default_bridge = MCPBridge(router=router)
    return _default_bridge