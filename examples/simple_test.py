#!/usr/bin/env python3
"""
简单的 TRAE CN 自动化测试示例
"""

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.trae_controller import TraeController
from src.test_framework import TestFramework, TestCase
from src.data_exporter import DataExporter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


async def main():
    print("=" * 60)
    print("TRAE CN UI 自动化测试示例")
    print("=" * 60)
    print()
    
    config.ensure_directories()
    
    framework = TestFramework()
    
    test_cases = [
        TestCase(
            id="demo_001",
            name="问候测试",
            prompt="你好，请做一个简单的自我介绍。",
            tags=["demo", "greeting"],
            timeout=30.0,
            take_screenshot=True
        ),
        TestCase(
            id="demo_002",
            name="代码生成测试",
            prompt="请写一个 JavaScript 函数来计算斐波那契数列。",
            tags=["demo", "code"],
            timeout=45.0,
            take_screenshot=True
        )
    ]
    
    for tc in test_cases:
        framework.add_test_case(tc)
    
    print(f"已加载 {len(framework.test_cases)} 个测试用例")
    print()
    
    def on_before_all():
        print(">>> 开始执行测试套件...")
        print()
    
    def on_after_each(test_case, result):
        status_emoji = {
            "passed": "✅",
            "failed": "❌",
            "timeout": "⏰",
            "running": "🔄",
            "pending": "⏳",
            "skipped": "⏭️"
        }.get(result.status.value, "❓")
        
        print(f"  {status_emoji} {test_case.name}: {result.status.value.upper()}")
        print(f"     耗时: {result.duration_ms}ms")
        if result.screenshot_path:
            print(f"     截图: {result.screenshot_path}")
        print()
    
    framework.add_hook("before_all", on_before_all)
    framework.add_hook("after_each", on_after_each)
    
    try:
        print("初始化 TRAE CN 控制器...")
        print("注意: 确保 TRAE CN 已经启动并开启了远程调试端口")
        print()
        
        results = await framework.run_all_tests()
        
        print()
        print("=" * 60)
        print("测试执行完成！")
        print("=" * 60)
        print()
        
        summary = framework.get_results_summary()
        print(f"总测试数: {summary['total_tests']}")
        print(f"状态统计: {summary['status_counts']}")
        print(f"总耗时: {summary['total_duration_ms']}ms")
        print(f"平均耗时: {summary['average_duration_ms']}ms")
        print()
        
        if results:
            print("导出测试结果...")
            exporter = DataExporter()
            exported_files = exporter.export_all_formats(results)
            
            print("导出的文件:")
            for fmt, path in exported_files.items():
                print(f"  {fmt.upper()}: {path}")
            print()
        
    except Exception as e:
        print(f"执行出错: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    finally:
        await framework.close()
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
