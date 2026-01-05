"""
Base Agent - Abstract base class for all autonomous agents
Provides common functionality for logging, AI access, and error handling
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from dataclasses import dataclass
from datetime import datetime
from loguru import logger

from autonomous_agents.ai_service import get_ai_service, AIService
from utils.memory import get_system_state, get_long_term_memory


@dataclass
class AgentResult:
    """Standard result format for agent operations"""
    success: bool
    data: Any = None
    message: str = ""
    error: Optional[str] = None
    execution_time: float = 0.0
    agent_name: str = ""


class BaseAgent(ABC):
    """
    Abstract base class for all agents
    
    Provides:
    - Logging with agent name
    - AI service access
    - Error handling and recovery
    - Execution tracking
    """
    
    def __init__(self, name: str):
        self.name = name
        self.ai_service: AIService = get_ai_service()
        self.system_state = get_system_state()
        self.memory = get_long_term_memory()
        self.logger = logger.bind(agent=name)
        self.execution_count = 0
        self.error_count = 0
        self.last_execution: Optional[datetime] = None
    
    @abstractmethod
    def execute(self, *args, **kwargs) -> AgentResult:
        """
        Execute the agent's main task
        Must be implemented by subclasses
        """
        pass
    
    def log_info(self, message: str):
        """Log info message"""
        self.logger.info(message)
    
    def log_success(self, message: str):
        """Log success message"""
        self.logger.success(message)
    
    def log_warning(self, message: str):
        """Log warning message"""
        self.logger.warning(message)
    
    def log_error(self, message: str, exception: Optional[Exception] = None):
        """Log error message and track in memory"""
        self.logger.error(message)
        self.error_count += 1
        
        if exception:
            self.memory.log_error(
                error_type=self.name,
                message=str(exception),
                context=message
            )
    
    def run(self, *args, **kwargs) -> AgentResult:
        """
        Run the agent with timing and error handling
        Wraps the execute method with common functionality
        """
        start_time = datetime.now()
        self.execution_count += 1
        
        self.log_info(f"Starting execution #{self.execution_count}")
        
        try:
            result = self.execute(*args, **kwargs)
            result.agent_name = self.name
            result.execution_time = (datetime.now() - start_time).total_seconds()
            
            if result.success:
                self.log_success(f"Completed in {result.execution_time:.2f}s")
            else:
                self.log_warning(f"Failed: {result.error}")
            
            self.last_execution = datetime.now()
            return result
            
        except Exception as e:
            self.log_error(f"Exception during execution: {e}", e)
            
            return AgentResult(
                success=False,
                error=str(e),
                execution_time=(datetime.now() - start_time).total_seconds(),
                agent_name=self.name
            )
    
    async def run_async(self, *args, **kwargs) -> AgentResult:
        """Async version of run"""
        import asyncio
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, lambda: self.run(*args, **kwargs))
    
    def get_status(self) -> Dict[str, Any]:
        """Get agent status"""
        return {
            "name": self.name,
            "online": self.ai_service.is_online(),
            "execution_count": self.execution_count,
            "error_count": self.error_count,
            "last_execution": self.last_execution.isoformat() if self.last_execution else None
        }
    
    def reset_stats(self):
        """Reset execution statistics"""
        self.execution_count = 0
        self.error_count = 0
        self.last_execution = None
