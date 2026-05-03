#!/usr/bin/env python3
"""
TRAE CN 连接测试脚本
用于验证 TRAE CN 是否在调试模式下运行，以及连接是否正常
"""

import asyncio
import sys
import json
from pathlib import Path

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

sys.path.insert(0, str(Path(__file__).parent))

from src.config import config


def check_debug_port(port: int = 9222) -> dict:
    """
    检查 TRAE CN 的调试端口是否开启
    """
    if not REQUESTS_AVAILABLE:
        return {
            "success": False,
            "error": "requests 库未安装",
            "hint": "请运行: pip install requests"
        }
    
    try:
        url = f"http://localhost:{port}/json/version"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "port": port,
                "browser_info": data,
                "message": "调试端口已开启，TRAE CN 正在运行"
            }
        else:
            return {
                "success": False,
                "port": port,
                "error": f"HTTP 状态码: {response.status_code}"
            }
    
    except requests.exceptions.ConnectionError:
        return {
            "success": False,
            "port": port,
            "error": "无法连接到调试端口",
            "hint": "请确保 TRAE CN 已启动并开启了远程调试"
        }
    except requests.exceptions.Timeout:
        return {
            "success": False,
            "port": port,
            "error": "连接超时"
        }
    except Exception as e:
        return {
            "success": False,
            "port": port,
            "error": str(e)
        }


def get_available_pages(port: int = 9222) -> dict:
    """
    获取 TRAE CN 中可用的页面/标签页
    """
    if not REQUESTS_AVAILABLE:
        return {"success": False, "error": "requests 库未安装"}
    
    try:
        url = f"http://localhost:{port}/json"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            pages = response.json()
            return {
                "success": True,
                "port": port,
                "pages_count": len(pages),
                "pages": pages
            }
        else:
            return {"success": False, "error": f"HTTP 状态码: {response.status_code}"}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def print_startup_guide():
    """
    打印启动 TRAE CN 调试模式的指南
    """
    print("\n" + "=" * 60)
    print("🚀 如何启动 TRAE CN 调试模式")
    print("=" * 60)
    print()
    
    print("方法 1: 使用提供的脚本 (推荐)")
    print("-" * 40)
    print("  ./scripts/start_trae_debug.sh")
    print()
    print("  或自定义路径:")
    print("  ./scripts/start_trae_debug.sh \"/path/to/TRAE CN\" 9222")
    print()
    
    print("方法 2: 手动启动")
    print("-" * 40)
    print("  macOS:")
    print('    "/Applications/TRAE CN.app/Contents/MacOS/TRAE CN" --remote-debugging-port=9222')
    print()
    print("  Windows:")
    print('    "C:\\Program Files\\TRAE CN\\TRAE CN.exe" --remote-debugging-port=9222')
    print()
    
    print("方法 3: 如果 TRAE CN 已经在运行")
    print("-" * 40)
    print("  1. 完全关闭 TRAE CN (包括后台进程)")
    print("  2. 使用上述方法之一重新启动")
    print()
    
    print("验证调试模式是否开启:")
    print("-" * 40)
    print("  1. 在浏览器中访问: http://localhost:9222")
    print("  2. 或运行此脚本再次检查")
    print("  3. 应该能看到 TRAE CN 的调试信息")
    print()


def main():
    print("=" * 60)
    print("🔍 TRAE CN 连接测试")
    print("=" * 60)
    print()
    
    port = config.trae_cn_debug_port
    print(f"检查调试端口: {port}")
    print()
    
    port_status = check_debug_port(port)
    
    if port_status["success"]:
        print("✅ 调试端口已开启!")
        print()
        
        if "browser_info" in port_status:
            info = port_status["browser_info"]
            print("📱 浏览器信息:")
            for key, value in info.items():
                print(f"   {key}: {value}")
            print()
        
        pages_info = get_available_pages(port)
        if pages_info["success"]:
            print(f"📄 可用页面数: {pages_info['pages_count']}")
            print()
            
            for i, page in enumerate(pages_info.get("pages", []), 1):
                print(f"  [{i}] {page.get('title', '无标题')}")
                print(f"      类型: {page.get('type', 'unknown')}")
                print(f"      URL: {page.get('url', 'unknown')}")
                print(f"      WebSocket: {page.get('webSocketDebuggerUrl', 'N/A')}")
                print()
        
        print("🎉 连接测试成功! TRAE CN 已准备好接受自动化测试。")
        print()
        print("下一步:")
        print("  1. 查看测试用例: python main.py list --test-json examples/test_cases.json")
        print("  2. 运行快速测试: python main.py test --prompt \"你好\"")
        print("  3. 运行完整测试: python main.py test --test-json examples/test_cases.json")
        print()
        
        return 0
    
    else:
        print("❌ 调试端口未开启")
        print()
        print(f"端口: {port_status.get('port', port)}")
        print(f"错误: {port_status.get('error', '未知错误')}")
        
        if "hint" in port_status:
            print(f"提示: {port_status['hint']}")
        
        print_startup_guide()
        
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
