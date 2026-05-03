import asyncio
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from .config import config
from .mcp_client import MCPClient


class TraeController:
    def __init__(self, mcp_client: MCPClient = None):
        self.logger = logging.getLogger(__name__)
        self.mcp = mcp_client or MCPClient()
        self.session_id: Optional[str] = None
        self._last_message_count = 0
    
    async def initialize(self) -> bool:
        self.logger.info("Initializing TRAE CN controller")
        
        config.ensure_directories()
        
        if not await self.mcp.connect_async():
            self.logger.error("Failed to connect to MCP Server")
            return False
        
        await asyncio.sleep(2)
        
        self.session_id = await self.mcp.get_session_id()
        if self.session_id:
            self.logger.info(f"Connected to TRAE CN. Session ID: {self.session_id}")
        else:
            self.logger.warning("Could not retrieve session ID")
        
        self._last_message_count = await self._get_message_count()
        
        return True
    
    async def _get_message_count(self) -> int:
        try:
            script = f"document.querySelectorAll('{config.message_content_selector}').length"
            result = await self.mcp.evaluate(script)
            return int(result.get("result", 0))
        except Exception:
            return 0
    
    async def send_message(self, message: str, wait_for_response: bool = True, timeout: float = 30.0) -> Dict[str, Any]:
        self.logger.info(f"Sending message: {message[:50]}...")
        
        result = {
            "success": False,
            "message_sent": message,
            "response": None,
            "timestamp": datetime.now().isoformat(),
            "session_id": self.session_id
        }
        
        try:
            await self.mcp.click(config.chat_input_selector)
            await asyncio.sleep(0.5)
            
            await self.mcp.fill(config.chat_input_selector, message)
            await asyncio.sleep(0.5)
            
            await self.mcp.click(config.send_button_selector)
            self.logger.info("Message sent, waiting for response...")
            
            result["success"] = True
            
            if wait_for_response:
                response_data = await self.wait_for_response(timeout)
                result["response"] = response_data
                result["response_text"] = response_data.get("text", "")
                result["response_timestamp"] = response_data.get("timestamp")
        
        except Exception as e:
            self.logger.error(f"Failed to send message: {e}")
            result["error"] = str(e)
        
        return result
    
    async def wait_for_response(self, timeout: float = 30.0, check_interval: float = 1.0) -> Dict[str, Any]:
        start_time = time.time()
        initial_count = self._last_message_count
        
        while time.time() - start_time < timeout:
            current_count = await self._get_message_count()
            
            if current_count > initial_count:
                self._last_message_count = current_count
                response_text = await self._get_last_message()
                
                self.logger.info(f"Response received: {response_text[:100]}...")
                
                return {
                    "text": response_text,
                    "message_index": current_count - 1,
                    "timestamp": datetime.now().isoformat()
                }
            
            await asyncio.sleep(check_interval)
        
        self.logger.warning(f"Timeout waiting for response after {timeout} seconds")
        return {
            "text": "",
            "error": f"Timeout after {timeout} seconds",
            "timestamp": datetime.now().isoformat()
        }
    
    async def _get_last_message(self) -> str:
        try:
            script = f"""
            (() => {{
                const messages = document.querySelectorAll('{config.message_content_selector}');
                if (messages.length > 0) {{
                    return messages[messages.length - 1].innerText;
                }}
                return '';
            }})()
            """
            result = await self.mcp.evaluate(script)
            return result.get("result", "")
        except Exception as e:
            self.logger.error(f"Failed to get last message: {e}")
            return ""
    
    async def take_screenshot(self, name_prefix: str = "") -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"{name_prefix}_{timestamp}.png" if name_prefix else f"screenshot_{timestamp}.png"
        path = str(config.test_screenshot_dir / name)
        
        try:
            result = await self.mcp.screenshot(path)
            self.logger.info(f"Screenshot saved to: {path}")
            return path
        except Exception as e:
            self.logger.error(f"Failed to take screenshot: {e}")
            return ""
    
    async def refresh_session(self) -> Optional[str]:
        self.session_id = await self.mcp.get_session_id()
        if self.session_id:
            self.logger.info(f"Session refreshed: {self.session_id}")
        return self.session_id
    
    async def execute_with_retry(self, operation, max_retries: int = 3, retry_delay: float = 1.0):
        last_error = None
        
        for attempt in range(max_retries):
            try:
                return await operation()
            except Exception as e:
                last_error = e
                self.logger.warning(f"Attempt {attempt + 1} failed: {e}")
                
                if attempt < max_retries - 1:
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2
        
        raise last_error
    
    def cleanup(self):
        self.mcp.stop()
        self.logger.info("TRAE CN controller cleaned up")
    
    async def __aenter__(self):
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
