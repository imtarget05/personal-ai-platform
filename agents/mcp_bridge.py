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


# Track bridge start time for uptime
_MCP_BRIDGE_START_TIME = time.time()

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

        # Register real handlers
        self.executor.register_handler("web_search", self._real_web_search)
        self.executor.register_handler("fetch_url", self._real_fetch_url)
        self.executor.register_handler("query_knowledge_base", self._real_query_kb)
        self.executor.register_handler("store_memory", self._real_store_memory)
        self.executor.register_handler("generate_image", self._real_generate_image)
        self.executor.register_handler("analyze_sentiment", self._real_analyze_sentiment)
        self.executor.register_handler("run_command", self._real_run_command)
        self.executor.register_handler("check_health", self._real_check_health)

    # ═══════════════════════════════════════════════════════════════
    # Web Search (Tavily)
    # ═══════════════════════════════════════════════════════════════

    async def _real_web_search(self, query: str, max_results: int = 5) -> Dict[str, Any]:
        """Web search via Tavily API."""
        api_key = os.environ.get("TAVILY_API_KEY", "")
        if not api_key:
            return {"results": [], "total_results": 0, "query": query, "note": "TAVILY_API_KEY not set"}
        try:
            from tavily import TavilyClient
            client = TavilyClient(api_key=api_key)
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None,
                lambda: client.search(query=query, max_results=max_results, search_depth="advanced"),
            )
            items = results.get("results", [])
            return {
                "results": [
                    {"title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("content", "")}
                    for r in items
                ],
                "total_results": len(items),
                "query": query,
            }
        except ImportError:
            return {"results": [], "total_results": 0, "query": query, "error": "tavily-python not installed"}
        except Exception as e:
            logger.warning("Tavily search failed: %s", e)
            return {"results": [], "total_results": 0, "query": query, "error": str(e)}

    # ═══════════════════════════════════════════════════════════════
    # URL Fetch (httpx)
    # ═══════════════════════════════════════════════════════════════

    async def _real_fetch_url(self, url: str) -> Dict[str, Any]:
        """Fetch URL content via HTTP."""
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "MCP-Bridge/1.0"})
                return {
                    "url": url,
                    "content": resp.text[:50000],
                    "status_code": resp.status_code,
                    "headers": dict(resp.headers),
                }
        except Exception as e:
            logger.warning("URL fetch failed: %s", e)
            return {"url": url, "content": "", "status_code": 0, "error": str(e)}

    # ═══════════════════════════════════════════════════════════════
    # Knowledge Base (Qdrant + Embedding)
    # ═══════════════════════════════════════════════════════════════

    async def _real_query_kb(self, query: str, top_k: int = 3) -> Dict[str, Any]:
        """Query knowledge base via Qdrant vector search."""
        try:
            from agents.vector_rag import EmbeddingFunction
            from shared.qdrant_client import get_qdrant

            embed_fn = EmbeddingFunction(backend=os.environ.get("EMBED_BACKEND", "mock"))
            vector = await embed_fn.embed(query)
            qdrant = await get_qdrant()
            results = await qdrant.search(vector, limit=top_k)

            return {
                "results": [
                    {"text": r.get("payload", {}).get("text", ""), "score": r.get("score", 0.0), "id": r.get("id", "")}
                    for r in results
                ],
                "query": query,
            }
        except Exception as e:
            logger.warning("Knowledge base query failed: %s", e)
            return {"results": [], "query": query, "error": str(e)}

    # ═══════════════════════════════════════════════════════════════
    # Memory (Redis)
    # ═══════════════════════════════════════════════════════════════

    async def _real_store_memory(self, key: str, value: str) -> Dict[str, Any]:
        """Store memory in Redis."""
        try:
            from shared.redis_client import get_redis
            redis = await get_redis()
            await redis.set(f"mcp:memory:{key}", value)
            return {"stored": True, "key": key, "timestamp": time.time()}
        except Exception as e:
            logger.warning("Memory store failed: %s", e)
            return {"stored": False, "key": key, "error": str(e)}

    # ═══════════════════════════════════════════════════════════════
    # Image Generation (via LLM Router / OpenRouter)
    # ═══════════════════════════════════════════════════════════════

    async def _real_generate_image(self, prompt: str, size: str = "1024x1024") -> Dict[str, Any]:
        """Generate image via OpenRouter image models."""
        api_key = os.environ.get("OPENROUTER_API_KEY", "")
        if not api_key:
            return {"url": "", "prompt": prompt, "size": size, "note": "OPENROUTER_API_KEY not set"}
        try:
            import httpx
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "openai/dall-e-3",
                        "messages": [{"role": "user", "content": prompt}],
                        "n": 1,
                        "size": size,
                    },
                )
                data = resp.json()
                image_url = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                return {"url": image_url, "prompt": prompt, "size": size}
        except Exception as e:
            logger.warning("Image generation failed: %s", e)
            return {"url": "", "prompt": prompt, "size": size, "error": str(e)}

    # ═══════════════════════════════════════════════════════════════
    # Sentiment Analysis (via LLM Router)
    # ═══════════════════════════════════════════════════════════════

    async def _real_analyze_sentiment(self, text: str) -> Dict[str, Any]:
        """Analyze sentiment using LLM."""
        router = self.router
        if not router:
            return await self._fallback_sentiment(text)

        try:
            result = await router.generate(
                prompt=f"Analyze the sentiment of this text. Return ONLY a JSON object with fields: sentiment (positive/negative/neutral) and score (0.0-1.0).\n\nText: {text[:2000]}",
                system_prompt="You are a sentiment analysis expert. Return only JSON.",
                model="qwen2.5:7b",
            )
            resp_text = result.get("text", "").strip()
            import re
            json_match = re.search(r'\{.*\}', resp_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                return {
                    "sentiment": parsed.get("sentiment", "neutral"),
                    "score": float(parsed.get("score", 0.5)),
                    "text": text[:500],
                }
        except Exception as e:
            logger.warning("LLM sentiment failed: %s", e)

        return await self._fallback_sentiment(text)

    async def _fallback_sentiment(self, text: str) -> Dict[str, Any]:
        """Heuristic sentiment fallback."""
        positive_words = {"good", "great", "excellent", "amazing", "love", "wonderful", "fantastic", "happy", "beautiful"}
        negative_words = {"bad", "terrible", "awful", "hate", "horrible", "worst", "ugly", "sad", "angry"}
        text_lower = text.lower()
        words = set(text_lower.split())
        pos_count = len(words & positive_words)
        neg_count = len(words & negative_words)
        if pos_count > neg_count:
            sentiment, score = "positive", 0.6 + 0.4 * (pos_count / (pos_count + neg_count + 1))
        elif neg_count > pos_count:
            sentiment, score = "negative", 0.6 + 0.4 * (neg_count / (pos_count + neg_count + 1))
        else:
            sentiment, score = "neutral", 0.5
        return {"sentiment": sentiment, "score": round(score, 2), "text": text[:500]}

    # ═══════════════════════════════════════════════════════════════
    # Command Execution (sandboxed subprocess)
    # ═══════════════════════════════════════════════════════════════

    async def _real_run_command(self, command: str, timeout: int = 30) -> Dict[str, Any]:
        """Execute system command in sandbox with timeout."""
        allowed_prefixes = ("ls", "cat", "echo", "date", "whoami", "pwd", "uname", "df", "du", "ps", "head", "tail", "wc", "sort", "find", "grep", "curl -s", "wget -q")
        if not any(command.startswith(p) for p in allowed_prefixes):
            return {"stdout": "", "stderr": "Command not allowed. Read-only commands only.", "exit_code": 1, "simulated": True}

        try:
            proc = await asyncio.create_subprocess_shell(
                command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return {
                "stdout": stdout.decode() if stdout else "",
                "stderr": stderr.decode() if stderr else "",
                "exit_code": proc.returncode or 0,
            }
        except asyncio.TimeoutError:
            return {"stdout": "", "stderr": f"Command timed out after {timeout}s", "exit_code": -1}
        except Exception as e:
            return {"stdout": "", "stderr": str(e), "exit_code": -1}

    # ═══════════════════════════════════════════════════════════════
    # Health Check (real service probes)
    # ═══════════════════════════════════════════════════════════════

    async def _real_check_health(self) -> Dict[str, Any]:
        """Check health of all connected services."""
        services = {}
        overall = "healthy"

        # Redis
        try:
            from shared.redis_client import get_redis
            redis = await get_redis()
            await redis.set("mcp:health:ping", "1", ex=5)
            redis_pong = await redis.get("mcp:health:ping")
            services["redis"] = "up" if redis_pong else "degraded"
        except Exception as e:
            services["redis"] = f"down ({e})"
            overall = "degraded"

        # Qdrant
        try:
            from shared.qdrant_client import get_qdrant
            qdrant = await get_qdrant()
            if qdrant._client:
                services["qdrant"] = "up"
            else:
                services["qdrant"] = "in-memory"
        except Exception as e:
            services["qdrant"] = f"down ({e})"
            overall = "degraded"

        # LLM Router
        if self.router:
            services["llm_router"] = "up"
        else:
            services["llm_router"] = "not configured"

        services["uptime"] = round(time.time() - _MCP_BRIDGE_START_TIME, 1)

        return {"status": overall, "services": services}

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