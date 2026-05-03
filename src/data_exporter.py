import json
import csv
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from .config import config
from .test_framework import TestResult


class DataExporter:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.output_dir = config.test_data_dir
    
    def ensure_output_dir(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def export_to_json(self, results: List[TestResult], filename: Optional[str] = None) -> str:
        self.ensure_output_dir()
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_results_{timestamp}.json"
        
        filepath = self.output_dir / filename
        
        data = {
            "export_timestamp": datetime.now().isoformat(),
            "total_tests": len(results),
            "results": [r.to_dict() for r in results]
        }
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Results exported to JSON: {filepath}")
        return str(filepath)
    
    def export_to_csv(self, results: List[TestResult], filename: Optional[str] = None) -> str:
        self.ensure_output_dir()
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_results_{timestamp}.csv"
        
        filepath = self.output_dir / filename
        
        rows = []
        for result in results:
            row = {
                "test_case_id": result.test_case_id,
                "test_case_name": result.test_case_name,
                "status": result.status.value,
                "prompt": result.prompt,
                "response": result.response,
                "session_id": result.session_id or "",
                "start_time": result.start_time,
                "end_time": result.end_time,
                "duration_ms": result.duration_ms,
                "screenshot_path": result.screenshot_path or "",
                "error_message": result.error_message or ""
            }
            rows.append(row)
        
        if rows:
            fieldnames = list(rows[0].keys())
            with open(filepath, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            
            self.logger.info(f"Results exported to CSV: {filepath}")
        else:
            self.logger.warning("No results to export to CSV")
        
        return str(filepath)
    
    def export_to_excel(self, results: List[TestResult], filename: Optional[str] = None) -> Optional[str]:
        if not PANDAS_AVAILABLE:
            self.logger.error("pandas not installed. Cannot export to Excel.")
            self.logger.info("Install pandas: pip install pandas openpyxl")
            return None
        
        self.ensure_output_dir()
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"test_results_{timestamp}.xlsx"
        
        filepath = self.output_dir / filename
        
        rows = []
        for result in results:
            row = {
                "测试用例ID": result.test_case_id,
                "测试用例名称": result.test_case_name,
                "状态": result.status.value,
                "提示词": result.prompt,
                "回复内容": result.response,
                "会话ID": result.session_id or "",
                "开始时间": result.start_time,
                "结束时间": result.end_time,
                "耗时(ms)": result.duration_ms,
                "截图路径": result.screenshot_path or "",
                "错误信息": result.error_message or ""
            }
            rows.append(row)
        
        if rows:
            df = pd.DataFrame(rows)
            
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name="测试结果", index=False)
                
                summary_data = {
                    "统计项": [
                        "总测试数",
                        "通过数",
                        "失败数",
                        "超时数",
                        "总耗时(ms)",
                        "平均耗时(ms)"
                    ],
                    "数值": [
                        len(results),
                        sum(1 for r in results if r.status.value == "passed"),
                        sum(1 for r in results if r.status.value == "failed"),
                        sum(1 for r in results if r.status.value == "timeout"),
                        sum(r.duration_ms for r in results),
                        sum(r.duration_ms for r in results) // len(results) if results else 0
                    ]
                }
                df_summary = pd.DataFrame(summary_data)
                df_summary.to_excel(writer, sheet_name="统计信息", index=False)
            
            self.logger.info(f"Results exported to Excel: {filepath}")
            return str(filepath)
        else:
            self.logger.warning("No results to export to Excel")
            return None
    
    def export_all_formats(self, results: List[TestResult], base_filename: Optional[str] = None) -> Dict[str, str]:
        self.logger.info(f"Exporting {len(results)} results to all formats...")
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if base_filename is None:
            base_filename = f"test_results_{timestamp}"
        
        exported_files = {}
        
        exported_files["json"] = self.export_to_json(results, f"{base_filename}.json")
        exported_files["csv"] = self.export_to_csv(results, f"{base_filename}.csv")
        
        excel_path = self.export_to_excel(results, f"{base_filename}.xlsx")
        if excel_path:
            exported_files["excel"] = excel_path
        
        self.logger.info(f"Export complete. Files: {list(exported_files.keys())}")
        return exported_files
    
    def load_from_json(self, filepath: str) -> List[Dict[str, Any]]:
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Results file not found: {filepath}")
        
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return data.get("results", [])
