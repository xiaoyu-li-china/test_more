import asyncio
import json
import logging
import time
from datetime import datetime
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable
from enum import Enum

from .config import config
from .trae_controller import TraeController


class RoundStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"


class SessionStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class RoundResult:
    round_number: int
    trae_session_id: str
    user_prompt: str
    task_type: str
    expected_completion: str
    expected_satisfaction: str
    actual_completion: str = ""
    actual_satisfaction: str = ""
    response_text: str = ""
    start_time: str = ""
    end_time: str = ""
    duration_ms: int = 0
    status: RoundStatus = RoundStatus.PENDING
    error_message: Optional[str] = None
    screenshot_path: Optional[str] = None
    actual_issues: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


@dataclass
class SessionResult:
    session_id: str
    session_name: str
    business_domain: str
    github_repo: str
    total_rounds: int
    start_time: str = ""
    end_time: str = ""
    duration_ms: int = 0
    status: SessionStatus = SessionStatus.PENDING
    rounds: List[RoundResult] = field(default_factory=list)
    error_message: Optional[str] = None
    actual_session_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        data["rounds"] = [r.to_dict() for r in self.rounds]
        return data
    
    def get_summary(self) -> Dict[str, Any]:
        completed = sum(1 for r in self.rounds if r.status == RoundStatus.COMPLETED)
        failed = sum(1 for r in self.rounds if r.status in [RoundStatus.FAILED, RoundStatus.TIMEOUT])
        pending = sum(1 for r in self.rounds if r.status == RoundStatus.PENDING)
        running = sum(1 for r in self.rounds if r.status == RoundStatus.RUNNING)
        
        return {
            "session_id": self.session_id,
            "session_name": self.session_name,
            "status": self.status.value,
            "total_rounds": self.total_rounds,
            "completed_rounds": completed,
            "failed_rounds": failed,
            "pending_rounds": pending,
            "running_rounds": running,
            "duration_ms": self.duration_ms
        }


class MultiRoundTestRunner:
    def __init__(self, workspaces_dir: str = None):
        self.logger = logging.getLogger(__name__)
        self.workspaces_dir = Path(workspaces_dir) if workspaces_dir else Path(__file__).parent.parent / "temp_workspaces"
        self.controller: Optional[TraeController] = None
        self.session_results: List[SessionResult] = []
        self._hooks: Dict[str, List[Callable]] = {
            "before_session": [],
            "after_session": [],
            "before_round": [],
            "after_round": []
        }
    
    def add_hook(self, hook_name: str, callback: Callable):
        if hook_name in self._hooks:
            self._hooks[hook_name].append(callback)
    
    async def _run_hooks(self, hook_name: str, *args, **kwargs):
        for callback in self._hooks[hook_name]:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(*args, **kwargs)
                else:
                    callback(*args, **kwargs)
            except Exception as e:
                self.logger.warning(f"Hook {hook_name} execution failed: {e}")
    
    def discover_sessions(self) -> List[Dict[str, Any]]:
        sessions = []
        
        if not self.workspaces_dir.exists():
            self.logger.warning(f"Workspaces directory not found: {self.workspaces_dir}")
            return sessions
        
        for session_dir in sorted(self.workspaces_dir.iterdir()):
            if session_dir.is_dir() and session_dir.name.startswith("session_"):
                session_info_file = session_dir / "session_info.json"
                if session_info_file.exists():
                    try:
                        with open(session_info_file, "r", encoding="utf-8") as f:
                            session_info = json.load(f)
                            session_info["directory"] = str(session_dir)
                            sessions.append(session_info)
                    except Exception as e:
                        self.logger.error(f"Failed to read session info from {session_dir}: {e}")
        
        self.logger.info(f"Discovered {len(sessions)} sessions")
        return sessions
    
    def _load_round_prompt(self, session_dir: Path, prompt_file: str) -> str:
        prompt_path = session_dir / prompt_file
        if not prompt_path.exists():
            self.logger.warning(f"Prompt file not found: {prompt_path}")
            return ""
        
        try:
            with open(prompt_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            prompt_lines = []
            in_prompt_section = False
            
            for line in content.split("\n"):
                if "## 用户提示词" in line:
                    in_prompt_section = True
                    continue
                
                if in_prompt_section:
                    if line.startswith("---") or line.startswith("##"):
                        break
                    if line.strip():
                        prompt_lines.append(line)
            
            if prompt_lines:
                return "\n".join(prompt_lines).strip()
            
            return content
            
        except Exception as e:
            self.logger.error(f"Failed to read prompt file {prompt_path}: {e}")
            return ""
    
    async def run_round(
        self,
        session_result: SessionResult,
        round_info: Dict[str, Any],
        session_dir: Path,
        timeout: float = 120.0
    ) -> RoundResult:
        round_number = round_info.get("round_number", 0)
        trae_session_id = round_info.get("trae_session_id", f"round_{round_number}")
        prompt_file = round_info.get("prompt_file", f"round_{round_number}_prompt.md")
        task_type = round_info.get("task_type", "unknown")
        expected_completion = round_info.get("expected_completion", "")
        expected_satisfaction = round_info.get("expected_satisfaction", "")
        
        self.logger.info(f"Running round {round_number}: {trae_session_id}")
        
        round_result = RoundResult(
            round_number=round_number,
            trae_session_id=trae_session_id,
            user_prompt=self._load_round_prompt(session_dir, prompt_file),
            task_type=task_type,
            expected_completion=expected_completion,
            expected_satisfaction=expected_satisfaction,
            start_time=datetime.now().isoformat(),
            status=RoundStatus.RUNNING
        )
        
        await self._run_hooks("before_round", session_result, round_result)
        
        try:
            if not round_result.user_prompt:
                raise ValueError(f"No prompt loaded for round {round_number}")
            
            if self.controller:
                response_data = await self.controller.send_message(
                    round_result.user_prompt,
                    wait_for_response=True,
                    timeout=timeout
                )
                
                round_result.response_text = response_data.get("response_text", "")
                
                if response_data.get("success"):
                    if round_result.response_text:
                        round_result.status = RoundStatus.COMPLETED
                        round_result.actual_completion = "完成"
                    else:
                        round_result.status = RoundStatus.TIMEOUT
                        round_result.error_message = "No response received"
                else:
                    round_result.status = RoundStatus.FAILED
                    round_result.error_message = response_data.get("error", "Unknown error")
                
                if config.test_screenshot_dir:
                    screenshot_path = await self.controller.take_screenshot(
                        f"{session_result.session_id}_round_{round_number}"
                    )
                    round_result.screenshot_path = screenshot_path
            else:
                round_result.response_text = f"[MOCK] 这是针对 '{round_result.user_prompt[:50]}...' 的模拟响应"
                round_result.status = RoundStatus.COMPLETED
                round_result.actual_completion = "完成"
                round_result.actual_satisfaction = "满意"
                self.logger.warning("Controller not available, using mock response")
        
        except asyncio.TimeoutError:
            round_result.status = RoundStatus.TIMEOUT
            round_result.error_message = f"Round timed out after {timeout} seconds"
            self.logger.error(f"Round {round_number} TIMEOUT")
        
        except Exception as e:
            round_result.status = RoundStatus.FAILED
            round_result.error_message = str(e)
            self.logger.error(f"Round {round_number} FAILED: {e}")
        
        finally:
            round_result.end_time = datetime.now().isoformat()
            start_dt = datetime.fromisoformat(round_result.start_time)
            end_dt = datetime.fromisoformat(round_result.end_time)
            round_result.duration_ms = int((end_dt - start_dt).total_seconds() * 1000)
        
        await self._run_hooks("after_round", session_result, round_result)
        
        return round_result
    
    async def run_session(
        self,
        session_info: Dict[str, Any],
        round_timeout: float = 120.0
    ) -> SessionResult:
        session_id = session_info.get("session_id", "unknown")
        session_name = session_info.get("session_name", "Unknown Session")
        business_domain = session_info.get("business_domain", "unknown")
        github_repo = session_info.get("github_repo", "")
        total_rounds = session_info.get("total_rounds", 0)
        rounds_info = session_info.get("rounds", [])
        session_dir = Path(session_info.get("directory", "."))
        
        self.logger.info(f"Starting session: {session_id} - {session_name}")
        
        session_result = SessionResult(
            session_id=session_id,
            session_name=session_name,
            business_domain=business_domain,
            github_repo=github_repo,
            total_rounds=total_rounds,
            start_time=datetime.now().isoformat(),
            status=SessionStatus.RUNNING
        )
        
        await self._run_hooks("before_session", session_result)
        
        try:
            for round_info in rounds_info:
                round_result = await self.run_round(
                    session_result,
                    round_info,
                    session_dir,
                    round_timeout
                )
                session_result.rounds.append(round_result)
                
                if round_result.status in [RoundStatus.FAILED, RoundStatus.TIMEOUT]:
                    self.logger.warning(f"Round {round_result.round_number} failed, continuing...")
                
                if round_info != rounds_info[-1]:
                    await asyncio.sleep(2)
            
            all_completed = all(r.status == RoundStatus.COMPLETED for r in session_result.rounds)
            session_result.status = SessionStatus.COMPLETED if all_completed else SessionStatus.FAILED
        
        except Exception as e:
            session_result.status = SessionStatus.FAILED
            session_result.error_message = str(e)
            self.logger.error(f"Session {session_id} FAILED: {e}")
        
        finally:
            session_result.end_time = datetime.now().isoformat()
            start_dt = datetime.fromisoformat(session_result.start_time)
            end_dt = datetime.fromisoformat(session_result.end_time)
            session_result.duration_ms = int((end_dt - start_dt).total_seconds() * 1000)
        
        await self._run_hooks("after_session", session_result)
        
        self.session_results.append(session_result)
        return session_result
    
    async def run_all_sessions(
        self,
        use_controller: bool = False,
        round_timeout: float = 120.0
    ) -> List[SessionResult]:
        self.logger.info("Starting multi-round test runner")
        
        sessions = self.discover_sessions()
        if not sessions:
            self.logger.warning("No sessions found to run")
            return []
        
        config.ensure_directories()
        
        if use_controller:
            self.logger.info("Initializing TRAE CN controller...")
            self.controller = TraeController()
            if not await self.controller.initialize():
                self.logger.error("Failed to initialize controller, will use mock mode")
                self.controller = None
        
        for session_info in sessions:
            await self.run_session(session_info, round_timeout)
        
        if self.controller:
            self.controller.cleanup()
        
        self.logger.info(f"Test run complete. {len(self.session_results)} sessions executed.")
        return self.session_results
    
    def get_overall_summary(self) -> Dict[str, Any]:
        if not self.session_results:
            return {"error": "No session results available"}
        
        total_sessions = len(self.session_results)
        completed_sessions = sum(1 for s in self.session_results if s.status == SessionStatus.COMPLETED)
        failed_sessions = sum(1 for s in self.session_results if s.status == SessionStatus.FAILED)
        
        total_rounds = sum(s.total_rounds for s in self.session_results)
        completed_rounds = sum(
            sum(1 for r in s.rounds if r.status == RoundStatus.COMPLETED)
            for s in self.session_results
        )
        failed_rounds = sum(
            sum(1 for r in s.rounds if r.status in [RoundStatus.FAILED, RoundStatus.TIMEOUT])
            for s in self.session_results
        )
        
        total_duration = sum(s.duration_ms for s in self.session_results)
        
        return {
            "total_sessions": total_sessions,
            "completed_sessions": completed_sessions,
            "failed_sessions": failed_sessions,
            "total_rounds": total_rounds,
            "completed_rounds": completed_rounds,
            "failed_rounds": failed_rounds,
            "total_duration_ms": total_duration,
            "sessions": [s.get_summary() for s in self.session_results]
        }
    
    def export_results(self, output_dir: str = None) -> Dict[str, str]:
        from .data_exporter import DataExporter
        
        if output_dir:
            original_output = config.test_data_dir
            config.test_data_dir = Path(output_dir)
        
        exporter = DataExporter()
        exported_files = {}
        
        all_rounds = []
        for session in self.session_results:
            for round_result in session.rounds:
                round_dict = round_result.to_dict()
                round_dict["session_id"] = session.session_id
                round_dict["session_name"] = session.session_name
                round_dict["business_domain"] = session.business_domain
                all_rounds.append(round_dict)
        
        if all_rounds:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            all_data = {
                "export_timestamp": datetime.now().isoformat(),
                "summary": self.get_overall_summary(),
                "sessions": [s.to_dict() for s in self.session_results]
            }
            
            json_path = config.test_data_dir / f"multi_round_results_{timestamp}.json"
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
            exported_files["json"] = str(json_path)
            
            if all_rounds:
                import csv
                csv_path = config.test_data_dir / f"multi_round_results_{timestamp}.csv"
                
                fieldnames = [
                    "session_id", "session_name", "business_domain",
                    "round_number", "trae_session_id", "task_type",
                    "status", "duration_ms",
                    "expected_completion", "expected_satisfaction",
                    "actual_completion", "actual_satisfaction",
                    "error_message", "screenshot_path"
                ]
                
                with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
                    writer.writeheader()
                    for row in all_rounds:
                        writer.writerow(row)
                
                exported_files["csv"] = str(csv_path)
        
        if output_dir:
            config.test_data_dir = original_output
        
        return exported_files
