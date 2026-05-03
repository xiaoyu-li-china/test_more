import asyncio
import logging
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum

from .config import config
from .trae_controller import TraeController


class TestStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    TIMEOUT = "timeout"


@dataclass
class TestCase:
    id: str
    name: str
    prompt: str
    expected_response: Optional[str] = None
    tags: List[str] = None
    timeout: float = 30.0
    take_screenshot: bool = True
    
    def __post_init__(self):
        if self.tags is None:
            self.tags = []


@dataclass
class TestResult:
    test_case_id: str
    test_case_name: str
    status: TestStatus
    prompt: str
    response: str
    session_id: Optional[str]
    start_time: str
    end_time: str
    duration_ms: int
    screenshot_path: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


class TestFramework:
    def __init__(self, controller: TraeController = None):
        self.logger = logging.getLogger(__name__)
        self.controller = controller or TraeController()
        self.test_cases: List[TestCase] = []
        self.results: List[TestResult] = []
        self._test_start_time: Optional[float] = None
        self._hooks: Dict[str, List[Callable]] = {
            "before_all": [],
            "before_each": [],
            "after_each": [],
            "after_all": []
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
    
    def load_test_cases_from_json(self, json_path: str) -> int:
        path = Path(json_path)
        if not path.exists():
            raise FileNotFoundError(f"Test cases file not found: {json_path}")
        
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        test_cases_data = data.get("test_cases", [])
        loaded_count = 0
        
        for item in test_cases_data:
            test_case = TestCase(
                id=item.get("id", f"tc_{len(self.test_cases)}"),
                name=item.get("name", f"Test {len(self.test_cases)}"),
                prompt=item["prompt"],
                expected_response=item.get("expected_response"),
                tags=item.get("tags", []),
                timeout=item.get("timeout", 30.0),
                take_screenshot=item.get("take_screenshot", True)
            )
            self.test_cases.append(test_case)
            loaded_count += 1
        
        self.logger.info(f"Loaded {loaded_count} test cases from {json_path}")
        return loaded_count
    
    def add_test_case(self, test_case: TestCase):
        self.test_cases.append(test_case)
    
    async def run_test(self, test_case: TestCase) -> TestResult:
        start_time = time.time()
        start_time_iso = datetime.now().isoformat()
        
        self.logger.info(f"Running test: {test_case.name} (ID: {test_case.id})")
        
        result = TestResult(
            test_case_id=test_case.id,
            test_case_name=test_case.name,
            status=TestStatus.RUNNING,
            prompt=test_case.prompt,
            response="",
            session_id=self.controller.session_id,
            start_time=start_time_iso,
            end_time="",
            duration_ms=0,
            screenshot_path=None,
            error_message=None,
            metadata={}
        )
        
        try:
            await self._run_hooks("before_each", test_case)
            
            response_data = await self.controller.send_message(
                test_case.prompt,
                wait_for_response=True,
                timeout=test_case.timeout
            )
            
            result.response = response_data.get("response_text", "")
            result.session_id = response_data.get("session_id")
            
            if response_data.get("success"):
                if result.response:
                    result.status = TestStatus.PASSED
                    self.logger.info(f"Test {test_case.name} PASSED")
                else:
                    result.status = TestStatus.TIMEOUT
                    result.error_message = "No response received"
                    self.logger.warning(f"Test {test_case.name} TIMEOUT")
            else:
                result.status = TestStatus.FAILED
                result.error_message = response_data.get("error", "Unknown error")
                self.logger.error(f"Test {test_case.name} FAILED: {result.error_message}")
            
            if test_case.take_screenshot:
                screenshot_path = await self.controller.take_screenshot(
                    f"test_{test_case.id}"
                )
                result.screenshot_path = screenshot_path
        
        except asyncio.TimeoutError:
            result.status = TestStatus.TIMEOUT
            result.error_message = f"Test timed out after {test_case.timeout} seconds"
            self.logger.error(f"Test {test_case.name} TIMEOUT: {result.error_message}")
        
        except Exception as e:
            result.status = TestStatus.FAILED
            result.error_message = str(e)
            self.logger.error(f"Test {test_case.name} FAILED: {e}")
        
        finally:
            end_time = time.time()
            result.end_time = datetime.now().isoformat()
            result.duration_ms = int((end_time - start_time) * 1000)
            
            await self._run_hooks("after_each", test_case, result)
        
        return result
    
    async def run_all_tests(self) -> List[TestResult]:
        self.logger.info(f"Starting test run with {len(self.test_cases)} test cases")
        self._test_start_time = time.time()
        
        config.ensure_directories()
        
        if not self.controller.session_id:
            self.logger.info("Initializing controller...")
            if not await self.controller.initialize():
                raise RuntimeError("Failed to initialize TRAE CN controller")
        
        await self._run_hooks("before_all")
        
        self.results = []
        
        for i, test_case in enumerate(self.test_cases, 1):
            self.logger.info(f"Test {i}/{len(self.test_cases)}: {test_case.name}")
            
            result = await self.run_test(test_case)
            self.results.append(result)
            
            if i < len(self.test_cases):
                await asyncio.sleep(1)
        
        await self._run_hooks("after_all", self.results)
        
        total_time = time.time() - self._test_start_time
        passed = sum(1 for r in self.results if r.status == TestStatus.PASSED)
        failed = sum(1 for r in self.results if r.status in [TestStatus.FAILED, TestStatus.TIMEOUT])
        
        self.logger.info(f"Test run completed: {passed} passed, {failed} failed, total time: {total_time:.2f}s")
        
        return self.results
    
    def get_results_summary(self) -> Dict[str, Any]:
        if not self.results:
            return {"error": "No test results available"}
        
        status_counts = {}
        total_duration = 0
        
        for result in self.results:
            status = result.status.value
            status_counts[status] = status_counts.get(status, 0) + 1
            total_duration += result.duration_ms
        
        return {
            "total_tests": len(self.results),
            "status_counts": status_counts,
            "total_duration_ms": total_duration,
            "average_duration_ms": total_duration // len(self.results) if self.results else 0,
            "session_id": self.results[0].session_id if self.results else None
        }
    
    async def close(self):
        self.controller.cleanup()
        self.logger.info("Test framework closed")
