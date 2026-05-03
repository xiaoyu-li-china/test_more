import os
from pathlib import Path
from dotenv import load_dotenv


class Config:
    def __init__(self):
        load_dotenv()
        
        self.trae_cn_path = os.getenv(
            "TRAE_CN_PATH",
            "/Applications/TRAE CN.app/Contents/MacOS/TRAE CN"
        )
        self.trae_cn_debug_port = int(os.getenv("TRAE_CN_DEBUG_PORT", "9222"))
        
        self.mcp_server_type = os.getenv("MCP_SERVER_TYPE", "electromcp")
        self.mcp_server_debug = os.getenv("MCP_SERVER_DEBUG", "false").lower() == "true"
        
        self.test_output_dir = Path(os.getenv("TEST_OUTPUT_DIR", "./output"))
        self.test_screenshot_dir = Path(os.getenv("TEST_SCREENSHOT_DIR", "./output/screenshots"))
        self.test_data_dir = Path(os.getenv("TEST_DATA_DIR", "./output/data"))
        
        self.default_timeout = int(os.getenv("DEFAULT_TIMEOUT", "30000"))
        self.element_wait_timeout = int(os.getenv("ELEMENT_WAIT_TIMEOUT", "5000"))
        self.page_load_timeout = int(os.getenv("PAGE_LOAD_TIMEOUT", "10000"))
        
        self.chat_input_selector = os.getenv("CHAT_INPUT_SELECTOR", ".chat-input textarea")
        self.send_button_selector = os.getenv("SEND_BUTTON_SELECTOR", ".send-button")
        self.message_content_selector = os.getenv("MESSAGE_CONTENT_SELECTOR", ".message-content")
        self.session_indicator_selector = os.getenv("SESSION_INDICATOR_SELECTOR", ".session-indicator")
    
    def ensure_directories(self):
        self.test_output_dir.mkdir(parents=True, exist_ok=True)
        self.test_screenshot_dir.mkdir(parents=True, exist_ok=True)
        self.test_data_dir.mkdir(parents=True, exist_ok=True)


config = Config()
