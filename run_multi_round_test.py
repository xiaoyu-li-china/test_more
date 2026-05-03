#!/usr/bin/env python3
"""
TRAE CN 多轮对话测试执行脚本
用于执行 temp_workspaces 目录下的多轮对话测试用例
"""

import asyncio
import argparse
import sys
import logging
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from src.config import config
from src.multi_round_test import MultiRoundTestRunner, SessionStatus, RoundStatus


def setup_logging(level: int = logging.INFO):
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )


def parse_args():
    parser = argparse.ArgumentParser(
        description="TRAE CN 多轮对话测试执行器"
    )
    
    parser.add_argument(
        "--workspaces", "-w",
        type=str,
        default=None,
        help="工作目录路径（包含 session_* 文件夹）"
    )
    
    parser.add_argument(
        "--session", "-s",
        type=str,
        default=None,
        help="指定要运行的会话 ID（例如：session_001），不指定则运行所有会话"
    )
    
    parser.add_argument(
        "--use-controller", "-c",
        action="store_true",
        help="使用实际的 TRAE CN 控制器（需要 TRAE CN 调试模式）"
    )
    
    parser.add_argument(
        "--mock", "-m",
        action="store_true",
        default=True,
        help="使用模拟模式（默认）"
    )
    
    parser.add_argument(
        "--round-timeout", "-t",
        type=float,
        default=120.0,
        help="每轮对话的超时时间（秒），默认 120 秒"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="结果输出目录"
    )
    
    parser.add_argument(
        "--list", "-l",
        action="store_true",
        help="只列出发现的会话，不执行测试"
    )
    
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出"
    )
    
    return parser.parse_args()


def print_session_info(session_info: dict, index: int):
    print(f"\n  [{index + 1}] {session_info.get('session_id', 'unknown')}: {session_info.get('session_name', 'Unknown')}")
    print(f"      业务领域: {session_info.get('business_domain', 'unknown')}")
    print(f"      总轮数: {session_info.get('total_rounds', 0)}")
    
    rounds = session_info.get('rounds', [])
    for i, round_info in enumerate(rounds, 1):
        print(f"        第 {round_info.get('round_number', i)} 轮: {round_info.get('task_type', 'unknown')}")
        print(f"          预期完成: {round_info.get('expected_completion', 'unknown')}")
        print(f"          预期满意度: {round_info.get('expected_satisfaction', 'unknown')}")


def print_summary(summary: dict):
    print("\n" + "=" * 60)
    print("📊 测试执行摘要")
    print("=" * 60)
    
    print(f"\n  总会话数: {summary.get('total_sessions', 0)}")
    print(f"  完成会话: {summary.get('completed_sessions', 0)}")
    print(f"  失败会话: {summary.get('failed_sessions', 0)}")
    
    print(f"\n  总轮数: {summary.get('total_rounds', 0)}")
    print(f"  完成轮数: {summary.get('completed_rounds', 0)}")
    print(f"  失败轮数: {summary.get('failed_rounds', 0)}")
    
    total_ms = summary.get('total_duration_ms', 0)
    total_sec = total_ms / 1000
    print(f"\n  总耗时: {total_sec:.2f} 秒 ({total_ms} ms")
    
    sessions = summary.get('sessions', [])
    if sessions:
        print("\n  各会话详情:")
        for s in sessions:
            status_emoji = {
                "completed": "✅",
                "failed": "❌",
                "running": "🔄",
                "pending": "⏳"
            }.get(s.get('status', 'unknown'), "❓")
            
            print(f"\n    {status_emoji} {s.get('session_id', 'unknown')}: {s.get('session_name', 'Unknown')}")
            print(f"        状态: {s.get('status', 'unknown')}")
            print(f"        完成: {s.get('completed_rounds', 0)}/{s.get('total_rounds', 0)} 轮")
            print(f"        耗时: {s.get('duration_ms', 0)} ms")


async def main():
    args = parse_args()
    
    log_level = logging.DEBUG if args.verbose else logging.INFO
    setup_logging(log_level)
    
    print("=" * 60)
    print("🚀 TRAE CN 多轮对话测试执行器")
    print("=" * 60)
    
    workspaces_dir = args.workspaces
    if workspaces_dir:
        workspaces_dir = Path(workspaces_dir)
    else:
        workspaces_dir = Path(__file__).parent / "temp_workspaces"
    
    print(f"\n工作目录: {workspaces_dir}")
    print(f"运行模式: {'实际控制器' if args.use_controller else '模拟模式'}")
    print(f"每轮超时: {args.round_timeout} 秒")
    
    runner = MultiRoundTestRunner(str(workspaces_dir))
    
    print("\n正在发现测试会话...")
    sessions = runner.discover_sessions()
    
    if not sessions:
        print(f"\n❌ 未在 {workspaces_dir} 中发现任何会话")
        print(f"   确保目录中存在 session_001, session_002 等文件夹")
        return 1
    
    print(f"\n✅ 发现 {len(sessions)} 个会话:")
    
    for i, session in enumerate(sessions):
        print_session_info(session, i)
    
    if args.list:
        print("\n📋 列出模式：不执行测试")
        return 0
    
    if args.session:
        filtered_sessions = [s for s in sessions if s.get('session_id') == args.session]
        if not filtered_sessions:
            print(f"\n❌ 未找到指定的会话: {args.session}")
            return 1
        sessions = filtered_sessions
        print(f"\n🎯 仅运行指定会话: {args.session}")
    
    print("\n" + "-" * 60)
    print("开始执行测试...")
    print("-" * 60)
    
    def on_before_session(sr):
        print(f"\n>>> 开始会话: {sr.session_id} - {sr.session_name}")
    
    def on_after_session(sr):
        print(f"<<< 会话结束: {sr.session_id} - 状态: {sr.status.value}")
    
    def on_before_round(sr, rr):
        print(f"\n    第 {rr.round_number} 轮: {rr.trae_session_id}")
    
    def on_after_round(sr, rr):
        print(f"        状态: {rr.status.value}, 耗时: {rr.duration_ms}ms")
    
    runner.add_hook("before_session", on_before_session)
    runner.add_hook("after_session", on_after_session)
    runner.add_hook("before_round", on_before_round)
    runner.add_hook("after_round", on_after_round)
    
    try:
        await runner.run_all_sessions(
            use_controller=args.use_controller,
            round_timeout=args.round_timeout
        )
        
        summary = runner.get_overall_summary()
        print_summary(summary)
        
        if args.output or config.test_data_dir:
            output_dir = args.output or str(config.test_data_dir)
            print(f"\n📁 正在导出结果到: {output_dir}")
            
            exported_files = runner.export_results(output_dir)
            
            print("\n导出的文件:")
            for fmt, path in exported_files.items():
                print(f"  {fmt.upper()}: {path}")
        
        print("\n" + "=" * 60)
        print("✅ 测试执行完成!")
        print("=" * 60)
        
        return 0
        
    except Exception as e:
        print(f"\n❌ 执行出错: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
