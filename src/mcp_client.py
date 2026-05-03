import asyncio
import json
import os
import subprocess
import logging
from typing import Any, Dict, Optional
from pathlib import Path

from .config import config


class MCPClient:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.mcp_process: Optional[subprocess.Popen] = None
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._request_id = 0
        self._connected = False
    
    def start_mcp_server(self) -> bool:
        try:
            self.logger.info(f"Starting MCP Server: {config.mcp_server_type}")
            
            env = os.environ.copy()
            env["ELECTRON_APP_PATH"] = config.trae_cn_path
            if config.mcp_server_debug:
                env["DEBUG"] = "electromcp:*"
            
            if config.mcp_server_type == "electromcp":
                cmd = ["npx", "electromcp"]
            else:
                cmd = ["npx", "@iflow-mcp/electron-mcp-server"]
            
            self.mcp_process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                bufsize=1
            )
            
            self.logger.info(f"MCP Server started with PID: {self.mcp_process.pid}")
            self._connected = True
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start MCP Server: {e}")
            return False
    
    async def connect_async(self) -> bool:
        try:
            self.logger.info("Connecting to MCP Server asynchronously")
            
            if not self._connected:
                self.start_mcp_server()
            
            await self._send_initialize()
            await self._send_notification("initialized")
            
            self.logger.info("MCP Client connected successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to MCP Server: {e}")
            return False
    
    async def _send_initialize(self) -> Dict[str, Any]:
        self._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-01-01",
                "clientInfo": {
                    "name": "trae-cn-automation",
                    "version": "1.0.0"
                },
                "capabilities": {
                    "tools": {}
                }
            }
        }
        
        return await self._send_request(request)
    
    async def _send_notification(self, method: str, params: Dict[str, Any] = None) -> None:
        if not self.mcp_process:
            return
        
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {}
        }
        
        message_str = json.dumps(notification) + "\n"
        self.mcp_process.stdin.write(message_str)
        self.mcp_process.stdin.flush()
    
    async def _send_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        if not self.mcp_process:
            raise RuntimeError("MCP Server not started")
        
        message_str = json.dumps(request) + "\n"
        self.mcp_process.stdin.write(message_str)
        self.mcp_process.stdin.flush()
        
        response_line = self.mcp_process.stdout.readline()
        if not response_line:
            raise RuntimeError("No response from MCP Server")
        
        try:
            return json.loads(response_line)
        except json.JSONDecodeError:
            self.logger.error(f"Invalid JSON response: {response_line}")
            raise
    
    async def list_tools(self) -> Dict[str, Any]:
        self._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": "tools/list"
        }
        
        return await self._send_request(request)
    
    async def call_tool(self, name: str, arguments: Dict[str, Any] = None) -> Dict[str, Any]:
        self._request_id += 1
        request = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments or {}
            }
        }
        
        return await self._send_request(request)
    
    async def click(self, selector: str) -> Dict[str, Any]:
        self.logger.info(f"Clicking element: {selector}")
        return await self.call_tool("click", {"selector": selector})
    
    async def fill(self, selector: str, value: str) -> Dict[str, Any]:
        self.logger.info(f"Filling element {selector} with: {value[:50]}...")
        return await self.call_tool("fill", {"selector": selector, "value": value})
    
    async def evaluate(self, script: str) -> Dict[str, Any]:
        self.logger.info(f"Evaluating script: {script[:50]}...")
        return await self.call_tool("evaluate", {"script": script})
    
    async def screenshot(self, path: str = None) -> Dict[str, Any]:
        self.logger.info("Taking screenshot")
        params = {}
        if path:
            params["path"] = path
        return await self.call_tool("screenshot", params)
    
    async def get_element_text(self, selector: str) -> str:
        script = f"document.querySelector('{selector}')?.innerText || ''"
        result = await self.evaluate(script)
        return result.get("result", "")
    
    async def get_session_id(self) -> Optional[str]:
        try:
            script = """
            (() => {
                const sessionElement = document.querySelector('""" + config.session_indicator_selector + """');
                if (sessionElement) {
                    return sessionElement.dataset.sessionId || sessionElement.getAttribute('data-session-id') || sessionElement.innerText;
                }
                
                const urlParams = new URLSearchParams(window.location.search);
                return urlParams.get('sessionId') || urlParams.get('session_id');
            })()
            """
            
            result = await self.evaluate(script)
            session_id = result.get("result")
            
            if session_id and str(session_id).strip():
                return str(session_id).strip()
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get session ID: {e}")
            return None
    
    def stop(self):
        if self.mcp_process:
            try:
                self.mcp_process.terminate()
                self.mcp_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.mcp_process.kill()
                self.mcp_process.wait()
            except Exception as e:
                self.logger.error(f"Error stopping MCP process: {e}")
            
            self.mcp_process = None
            self._connected = False
            self.logger.info("MCP Server stopped")
