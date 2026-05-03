#!/usr/bin/env python3
"""
从 JSON 文件加载测试用例并执行
"""

import asyncio
import logging
import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import config
from src.test_framework import TestFramework
from src.data_exporter import DataExporter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="TRAE CN UI 自动化测试 - 从 JSON 加载测试用例"
    )
    parser.add_argument(
        "--test-json", "-j",
        type=str,
        default=str(Path(__file__).parent / "test_cases.json"),
        help="测试用例 JSON 文件路径"
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default=None,
        help="输出目录路径"
    )
    parser.add_argument(
        "--no-screenshot",
        action="store_true",
        help="不截图"
    )
    parser.add_argument(
        "--export-format",
        type=str,
        choices=["json", "csv", "excel", "all"],
        default="all",
        help="导出格式"
    )
    
    return parser.parse_args()


async def main():
    args = parse_args()
    
    print("=" * 60)
    print("TRAE CN UI 自动化测试 (JSON 模式)")
    print("=" * 60)
    print()
    
    if args.output_dir:
        config.test_output_dir = Path(args.output_dir)
        config.test_screenshot_dir = config.test_output_dir / "screenshots"
        config.test_data_dir = config.test_output_dir / "data"
    
    config.ensure_directories()
    
    test_json_path = Path(args.test_json)
    if not test_json_path.exists():
        print(f"错误: 找不到测试用例文件: {test_json_path}")
        return 1
    
    framework = TestFramework()
    
    print(f"加载测试用例: {test_json_path}")
    try:
        framework.load_test_cases_from_json(str(test_json_path))
    except Exception as e:
        print(f"加载测试用例失败: {e}")
        return 1
    
    if args.no_screenshot:
        for tc in framework.test_cases:
            tc.take_screenshot = False
    
    print(f"已加载 {len(framework.test_cases)} 个测试用例")
    print()
    
    def on_after_each(test_case, result):
        status_map = {
            "passed": ("✅", "通过"),
            "failed": ("❌", "失败"),
            "timeout": ("⏰", "超时"),
            "running": ("🔄", "运行中"),
            "pending": ("⏳", "等待中"),
            "skipped": ("⏭️", "跳过")
        }
        emoji, text = status_map.get(result.status.value, ("❓", "未知"))
        print(f"  {emoji} [{test_case.id}] {test_case.name}")
        print(f"     状态: {text}")
        print(f"     耗时: {result.duration_ms}ms")
        if result.error_message:
            print(f"     错误: {result.error_message[:100]}...")
        print()
    
    framework.add_hook("after_each", on_after_each)
    
    try:
        print("开始执行测试...")
        print()
        
        results = await framework.run_all_tests()
        
        print()
        print("=" * 60)
        print("测试完成！")
        print("=" * 60)
        print()
        
        summary = framework.get_results_summary()
        status_counts = summary.get("status_counts", {})
        
        print(f"📊 测试统计:")
        print(f"   总测试数: {summary['total_tests']}")
        print(f"   通过: {status_counts.get('passed', 0)}")
        print(f"   失败: {status_counts.get('failed', 0)}")
        print(f"   超时: {status_counts.get('timeout', 0)}")
        print(f"   总耗时: {summary['total_duration_ms']}ms")
        print()
        
        if results:
            exporter = DataExporter()
            
            if args.export_format == "all":
                exported = exporter.export_all_formats(results)
                print("📁 导出文件:")
                for fmt, path in exported.items():
                    print(f"   {fmt.upper()}: {path}")
            else:
                if args.export_format == "json":
                    path = exporter.export_to_json(results)
                elif args.export_format == "csv":
                    path = exporter.export_to_csv(results)
                elif args.export_format == "excel":
                    path = exporter.export_to_excel(results)
                else:
                    path = None
                
                if path:
                    print(f"📁 导出文件: {path}")
        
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
