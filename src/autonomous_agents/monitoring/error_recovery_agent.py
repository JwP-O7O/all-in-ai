"""
ErrorRecoveryAgent - Self-Healing Agent
Monitors for errors and attempts automatic recovery
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import traceback
import sys
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from enum import Enum

from loguru import logger

from autonomous_agents.base_agent import BaseAgent, AgentResult
from autonomous_agents.ai_service import get_ai_service
from .dependency_manager import DependencyManager
from utils.memory import get_long_term_memory, get_system_state


class ErrorSeverity(Enum):
    """Error severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ErrorRecord:
    """Record of an error occurrence"""
    error_type: str
    message: str
    traceback: str
    timestamp: datetime
    context: Dict[str, Any]
    severity: ErrorSeverity
    resolved: bool = False
    resolution: Optional[str] = None
    attempts: int = 0


class ErrorRecoveryAgent(BaseAgent):
    """
    ErrorRecoveryAgent
    
    Role: Self-Healing Monitor
    Responsibility: Detect and recover from errors automatically
    
    Features:
    - Error pattern detection
    - Automatic recovery strategies
    - Rollback capabilities
    - Learning from past errors
    """
    
    def __init__(self):
        super().__init__("ErrorRecoveryAgent")
        self.dependency_manager = DependencyManager()
        self.memory = get_long_term_memory()
        self.state = get_system_state()
        
        # Error tracking
        self.error_history: List[ErrorRecord] = []
        self.recovery_strategies: Dict[str, Callable] = {}
        
        # Register default recovery strategies
        self._register_default_strategies()
    
    def _register_default_strategies(self):
        """Register default error recovery strategies"""
        self.recovery_strategies = {
            "ImportError": self._recover_import_error,
            "ModuleNotFoundError": self._recover_import_error,
            "FileNotFoundError": self._recover_file_error,
            "PermissionError": self._recover_permission_error,
            "ConnectionError": self._recover_connection_error,
            "TimeoutError": self._recover_timeout_error,
            "JSONDecodeError": self._recover_json_error,
            "SyntaxError": self._recover_syntax_error,
        }
    
    def execute(self, error: Optional[Exception] = None, context: Optional[Dict] = None) -> AgentResult:
        """
        Attempt to recover from an error
        
        Args:
            error: The exception to recover from
            context: Additional context about the error
        
        Returns:
            AgentResult with recovery status
        """
        if error is None:
            # Run health check
            return self._run_health_check()
        
        return self._handle_error(error, context or {})
    
    def _handle_error(self, error: Exception, context: Dict[str, Any]) -> AgentResult:
        """Handle an error and attempt recovery"""
        error_type = type(error).__name__
        
        self.log_warning(f"Handling {error_type}: {str(error)}")
        
        # Create error record
        record = ErrorRecord(
            error_type=error_type,
            message=str(error),
            traceback=traceback.format_exc(),
            timestamp=datetime.now(),
            context=context,
            severity=self._assess_severity(error)
        )
        
        self.error_history.append(record)
        
        # Log to long-term memory
        self.memory.log_error(
            error_type=error_type,
            message=str(error),
            context=str(context)
        )
        
        # Check for repeated errors
        if self._is_repeated_error(error_type):
            self.log_warning(f"Repeated {error_type} detected, escalating...")
            record.severity = ErrorSeverity.HIGH
        
        # Attempt recovery
        recovery_result = self._attempt_recovery(record)
        
        if recovery_result.success:
            record.resolved = True
            record.resolution = recovery_result.message
            self.log_success(f"Recovered from {error_type}")
        else:
            record.attempts += 1
            self.log_error(f"Could not recover from {error_type}")
        
        return recovery_result
    
    def _assess_severity(self, error: Exception) -> ErrorSeverity:
        """Assess the severity of an error"""
        error_type = type(error).__name__
        
        critical_errors = {"SystemExit", "KeyboardInterrupt", "MemoryError"}
        high_errors = {"RuntimeError", "RecursionError", "OSError"}
        medium_errors = {"ValueError", "TypeError", "AttributeError"}
        
        if error_type in critical_errors:
            return ErrorSeverity.CRITICAL
        elif error_type in high_errors:
            return ErrorSeverity.HIGH
        elif error_type in medium_errors:
            return ErrorSeverity.MEDIUM
        else:
            return ErrorSeverity.LOW
    
    def _is_repeated_error(self, error_type: str, window_minutes: int = 5) -> bool:
        """Check if this error type has occurred recently"""
        cutoff = datetime.now() - timedelta(minutes=window_minutes)
        recent_same_type = [
            e for e in self.error_history
            if e.error_type == error_type and e.timestamp > cutoff
        ]
        return len(recent_same_type) >= 3
    
    def _attempt_recovery(self, record: ErrorRecord) -> AgentResult:
        """Attempt to recover from an error"""
        error_type = record.error_type
        
        # Check for registered strategy
        if error_type in self.recovery_strategies:
            strategy = self.recovery_strategies[error_type]
            return strategy(record)
        
        # Try AI-assisted recovery
        return self._ai_assisted_recovery(record)
    
    def _recover_import_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from import errors by installing missing packages"""
        self.log_info("Attempting to install missing package...")
        
        # Extract module name from error message
        import re
        match = re.search(r"No module named '(\S+)'", record.message)
        
        if match:
            module_name = match.group(1).split('.')[0]
            return self.dependency_manager.run(module_name)
        
        # Try scanning for all missing
        return self.dependency_manager.run()
    
    def _recover_file_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from file not found errors"""
        self.log_info("Attempting to recover from file error...")
        
        # Extract file path from error
        import re
        match = re.search(r"'([^']+)'", record.message)
        
        if match:
            file_path = match.group(1)
            
            # Check if it's a data file we can create
            if 'data/' in file_path or file_path.endswith('.json'):
                try:
                    from pathlib import Path
                    path = Path(file_path)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    
                    if file_path.endswith('.json'):
                        path.write_text('{}')
                    else:
                        path.touch()
                    
                    return AgentResult(
                        success=True,
                        message=f"Created missing file: {file_path}"
                    )
                except Exception as e:
                    return AgentResult(
                        success=False,
                        error=f"Could not create file: {e}"
                    )
        
        return AgentResult(
            success=False,
            error="Could not recover from file error"
        )
    
    def _recover_permission_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from permission errors"""
        self.log_info("Attempting to recover from permission error...")
        
        # Try changing permissions
        import re
        match = re.search(r"'([^']+)'", record.message)
        
        if match:
            file_path = match.group(1)
            try:
                import os
                os.chmod(file_path, 0o755)
                return AgentResult(
                    success=True,
                    message=f"Fixed permissions for: {file_path}"
                )
            except Exception:
                pass
        
        return AgentResult(
            success=False,
            error="Could not fix permissions"
        )
    
    def _recover_connection_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from connection errors"""
        self.log_info("Attempting to recover from connection error...")
        
        # Wait and suggest retry
        import time
        time.sleep(2)
        
        return AgentResult(
            success=True,
            data={"action": "retry"},
            message="Connection error - will retry"
        )
    
    def _recover_timeout_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from timeout errors"""
        self.log_info("Attempting to recover from timeout...")
        
        return AgentResult(
            success=True,
            data={"action": "retry_with_longer_timeout"},
            message="Timeout - will retry with longer timeout"
        )
    
    def _recover_json_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from JSON decode errors"""
        self.log_info("Attempting to recover from JSON error...")
        
        # If it's a data file, try to reset it
        context = record.context
        if 'file_path' in context:
            try:
                from pathlib import Path
                path = Path(context['file_path'])
                path.write_text('{}')
                
                return AgentResult(
                    success=True,
                    message=f"Reset corrupted JSON file: {path}"
                )
            except Exception:
                pass
        
        return AgentResult(
            success=False,
            error="Could not recover from JSON error"
        )
    
    def _recover_syntax_error(self, record: ErrorRecord) -> AgentResult:
        """Recover from syntax errors using AI"""
        self.log_info("Attempting to fix syntax error with AI...")
        
        # This would need the file content to fix
        return self._ai_assisted_recovery(record)
    
    def _ai_assisted_recovery(self, record: ErrorRecord) -> AgentResult:
        """Use AI to suggest recovery actions"""
        self.log_info("Attempting AI-assisted recovery...")
        
        prompt = f"""An error occurred in the system. Suggest a recovery action.

ERROR TYPE: {record.error_type}
MESSAGE: {record.message}
CONTEXT: {record.context}

TRACEBACK:
{record.traceback[:2000]}

Suggest ONE specific action to recover from this error.
If you can provide code to fix it, do so.
If the error is unrecoverable, explain why."""
        
        result = self.ai_service.generate(
            prompt=prompt,
            system_instruction="You are an error recovery specialist. Provide specific, actionable recovery suggestions.",
            temperature=0.3
        )
        
        if result.success:
            return AgentResult(
                success=True,
                data={"ai_suggestion": result.text},
                message=f"AI suggestion: {result.text[:200]}"
            )
        
        return AgentResult(
            success=False,
            error="Could not generate recovery suggestion"
        )
    
    def _run_health_check(self) -> AgentResult:
        """Run a system health check"""
        self.log_info("Running health check...")
        
        issues = []
        
        # Check AI service
        if not self.ai_service.is_online():
            issues.append("AI service is offline")
        
        # Check for recent errors
        recent_errors = [
            e for e in self.error_history
            if e.timestamp > datetime.now() - timedelta(hours=1)
            and not e.resolved
        ]
        
        if len(recent_errors) > 5:
            issues.append(f"{len(recent_errors)} unresolved errors in last hour")
        
        # Check dependencies
        dep_result = self.dependency_manager.run()
        if not dep_result.success:
            issues.append("Missing dependencies detected")
        
        # Calculate health score
        health_score = 100 - (len(issues) * 20)
        health_score = max(0, min(100, health_score))
        
        self.state.set("health_score", health_score)
        
        if issues:
            return AgentResult(
                success=False,
                data={"issues": issues, "health_score": health_score},
                message=f"Health check found {len(issues)} issue(s)"
            )
        else:
            return AgentResult(
                success=True,
                data={"health_score": health_score},
                message="System healthy"
            )
    
    def register_strategy(self, error_type: str, strategy: Callable):
        """Register a custom recovery strategy"""
        self.recovery_strategies[error_type] = strategy
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get a summary of recent errors"""
        cutoff = datetime.now() - timedelta(hours=24)
        recent = [e for e in self.error_history if e.timestamp > cutoff]
        
        by_type = {}
        for error in recent:
            if error.error_type not in by_type:
                by_type[error.error_type] = {"count": 0, "resolved": 0}
            by_type[error.error_type]["count"] += 1
            if error.resolved:
                by_type[error.error_type]["resolved"] += 1
        
        return {
            "total_errors": len(recent),
            "resolved": sum(1 for e in recent if e.resolved),
            "by_type": by_type
        }
