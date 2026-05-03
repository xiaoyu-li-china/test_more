#!/usr/bin/env python3
"""
TRAE CN UI 自动化测试主入口
"""

import asyncio
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.config import config
from src.test_framework import TestFramework
from src.data_exporter import DataExporter


def parse_args():
    parser = argparse.ArgumentParser(
        description="TRAE CN UI 自动化测试框架"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    test_parser = subparsers.add_parser("test", help="执行测试")
    test_parser.add_argument(
        "--test-json", "-j",
        type=str,
        default=None,
        help="测试用例 JSON 文件路径"
    )
    test_parser.add_argument(
        "--prompt", "-p",
        type=str,
        default=None,
        help="单个提示词（用于快速测试）"
    )
    test_parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default=None,
        help="输出目录路径"
    )
    test_parser.add_argument(
        "--no-screenshot",
        action="store_true",
        help="不截图"
    )
    test_parser.add_argument(
        "--export-format",
        type=str,
        choices=["json", "csv", "excel", "all"],
        default="all",
        help="导出格式"
    )
    test_parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="单轮测试超时时间（秒）"
    )
    
    list_parser = subparsers.add_parser("list", help="列出测试用例")
    list_parser.add_argument(
        "--test-json", "-j",
        type=str,
        default=str(Path(__file__).parent / "examples" / "test_cases.json"),
        help="测试用例 JSON 文件路径"
    )
    
    return parser.parse_args()


async def cmd_list(args):
    json_path = Path(args.test_json)
    if not json_path.exists():
        print(f"错误: 找不到测试用例文件: {json_path}")
        return 1
    
    import json
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    test_cases = data.get("test_cases", [])
    
    print("=" * 60)
    print(f"测试套件: {data.get('test_suite_name', '未命名')}")
    print(f"描述: {data.get('description', '无')}")
    print("=" * 60)
    print()
    
    if not test_cases:
        print("没有找到测试用例")
        return 0
    
    print(f"共 {len(test_cases)} 个测试用例:")
    print()
    
    for i, tc in enumerate(test_cases, 1):
        print(f"  [{i}] {tc.get('id', '???')}: {tc.get('name', '未命名')}")
        print(f"      提示词: {tc.get('prompt', '')[:80]}...")
        print(f"      标签: {', '.join(tc.get('tags', [])) or '无'}")
        print(f"      超时: {tc.get('timeout', 30.0)}秒")
        print(f"      截图: {'是' if tc.get('take_screenshot', True) else '否'}")
        print()
    
    return 0


async def cmd_test(args):
    print("=" * 60)
    print("TRAE CN UI 自动化测试")
    print("=" * 60)
    print()
    
    if args.output_dir:
        config.test_output_dir = Path(args.output_dir)
        config.test_screenshot_dir = config.test_output_dir / "screenshots"
        config.test_data_dir = config.test_output_dir / "data"
    
    config.ensure_directories()
    
    framework = TestFramework()
    
    if args.test_json:
        json_path = Path(args.test_json)
        if not json_path.exists():
            print(f"错误: 找不到测试用例文件: {json_path}")
            return 1
        
        print(f"加载测试用例: {json_path}")
        try:
            framework.load_test_cases_from_json(str(json_path))
        except Exception as e:
            print(f"加载测试用例失败: {e}")
            return 1
        
        print(f"已加载 {len(framework.test_cases)} 个测试用例")
    
    elif args.prompt:
        from src.test_framework import TestCase
        
        test_case = TestCase(
            id="quick_test_001",
            name="快速测试",
            prompt=args.prompt,
            timeout=args.timeout,
            take_screenshot=not args.no_screenshot
        )
        framework.add_test_case(test_case)
        print(f"已创建快速测试用例: {args.prompt[:50]}...")
    
    else:
        print("错误: 请提供 --test-json 或 --prompt 参数")
        print()
        print("示例:")
        print("  python main.py test --prompt \"你好\"")
        print("  python main.py test --test-json examples/test_cases.json")
        return 1
    
    if args.no_screenshot:
        for tc in framework.test_cases:
            tc.take_screenshot = False
    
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
        print(f"  {emoji} [{test_case.id}] {test_case.name} - {text}")
        print(f"     耗时: {result.duration_ms}ms")
        if result.error_message:
            print(f"     错误: {result.error_message[:100]}...")
        print()
    
    framework.add_hook("after_each", on_after_each)
    
    try:
        print("开始执行测试...")
        print("注意: 确保 TRAE CN 已经启动并开启了远程调试端口")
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


async def main():
    args = parse_args()
    
    if args.command == "list":
        return await cmd_list(args)
    elif args.command == "test":
        return await cmd_test(args)
    else:
        print("=" * 60)
        print("TRAE CN UI 自动化测试框架")
        print("=" * 60)
        print()
        print("使用方法:")
        print("  python main.py test --prompt \"你的提示词\"")
        print("  python main.py test --test-json examples/test_cases.json")
        print("  python main.py list --test-json examples/test_cases.json")
        print()
        print("示例:")
        print("  # 快速测试单个提示词")
        print("  python main.py test --prompt \"你好，请做一个自我介绍\"")
        print()
        print("  # 运行预定义的测试用例")
        print("  python main.py test --test-json examples/test_cases.json")
        print()
        print("  # 查看测试用例列表")
        print("  python main.py list --test-json examples/test_cases.json")
        return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
