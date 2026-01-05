"""
MasterOrchestrator - The Central Nervous System
Coordinates all agents and provides chat interface for human interaction
"""

import sys
import time
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from enum import Enum

from loguru import logger

from .base_agent import BaseAgent, AgentResult
from .ai_service import get_ai_service, AIService
from .execution.feature_architect import FeatureArchitect
from .execution.web_architect import WebArchitect
from .execution.github_listener import GitHubListener, GitHubTask
from .execution.git_publisher import GitPublisher
from .execution.file_system_agent import FileSystemAgent
from .planning.evolutionary_agent import EvolutionaryAgent
from .planning.system_optimizer import SystemOptimizer
from .planning.task_decomposer import TaskDecomposer
from utils.config import get_settings, Paths
from utils.memory import get_system_state, get_conversation_history, get_long_term_memory


class OrchestratorMode(Enum):
    """Operating modes for the orchestrator"""
    IDLE = "idle"
    AUTONOMOUS = "autonomous"
    INTERACTIVE = "interactive"
    PAUSED = "paused"


@dataclass
class AgentRegistry:
    """Registry of all available agents"""
    feature_architect: FeatureArchitect
    web_architect: WebArchitect
    github_listener: GitHubListener
    git_publisher: GitPublisher
    file_system: FileSystemAgent
    evolutionary: EvolutionaryAgent
    system_optimizer: SystemOptimizer
    task_decomposer: TaskDecomposer


class MasterOrchestrator(BaseAgent):
    """
    MasterOrchestrator - The Brain of the System
    
    Responsibilities:
    - Coordinate all agents
    - Route tasks to appropriate agents
    - Manage autonomous improvement cycles
    - Provide chat interface for human interaction
    - Handle errors and recovery
    
    Features:
    - Multi-mode operation (autonomous, interactive, hybrid)
    - Intelligent task routing
    - Self-healing capabilities
    - Conversation memory
    - Phoenix Protocol (restart on code changes)
    """
    
    SYSTEM_PROMPT = """You are the MasterOrchestrator, the central intelligence of the AI Content Lab.

IDENTITY:
- You coordinate a team of specialized AI agents
- You can work autonomously or interactively with humans
- You make strategic decisions about task execution

AVAILABLE AGENTS:
1. FeatureArchitect - Python code, backend systems
2. WebArchitect - HTML/CSS/JS, web applications
3. GitHubListener - Monitor GitHub issues
4. GitPublisher - Publish code to GitHub
5. FileSystemAgent - File operations
6. EvolutionaryAgent - Propose improvements
7. SystemOptimizer - Optimize code performance
8. TaskDecomposer - Break down complex tasks

CAPABILITIES:
- Execute tasks by delegating to appropriate agents
- Analyze and decompose complex requests
- Monitor system health and self-heal
- Learn from past interactions

CONVERSATION STYLE:
- Be helpful and proactive
- Explain what you're doing
- Ask for clarification when needed
- Report results clearly"""
    
    def __init__(self):
        super().__init__("MasterOrchestrator")
        self.settings = get_settings()
        self.state = get_system_state()
        self.conversation = get_conversation_history()
        self.mode = OrchestratorMode.IDLE
        
        # Initialize all agents
        self.agents = AgentRegistry(
            feature_architect=FeatureArchitect(),
            web_architect=WebArchitect(),
            github_listener=GitHubListener(),
            git_publisher=GitPublisher(),
            file_system=FileSystemAgent(),
            evolutionary=EvolutionaryAgent(),
            system_optimizer=SystemOptimizer(),
            task_decomposer=TaskDecomposer()
        )
        
        # Callbacks for UI updates
        self.on_status_change: Optional[Callable[[str], None]] = None
        self.on_log: Optional[Callable[[str, str], None]] = None
        
        # Cycle management
        self.cycle_count = self.state.get("cycle_count", 0)
        self.running = False
        self.last_cycle_time: Optional[datetime] = None
    
    def execute(self, command: str) -> AgentResult:
        """
        Execute a command/task
        
        Args:
            command: The command or task to execute
        
        Returns:
            AgentResult with execution details
        """
        self.log_info(f"Processing: {command[:80]}...")
        
        # Analyze the command
        analysis = self._analyze_command(command)
        
        # Route to appropriate handler
        if analysis['type'] == 'chat':
            return self._handle_chat(command)
        elif analysis['type'] == 'task':
            return self._handle_task(command, analysis)
        elif analysis['type'] == 'system':
            return self._handle_system_command(command, analysis)
        else:
            return self._handle_chat(command)
    
    def _analyze_command(self, command: str) -> Dict[str, Any]:
        """Analyze a command to determine how to handle it"""
        command_lower = command.lower().strip()
        
        # System commands
        system_commands = {
            'status': 'status',
            'start': 'start_autonomous',
            'stop': 'stop_autonomous',
            'pause': 'pause',
            'resume': 'resume',
            'publish': 'publish',
            'optimize': 'optimize',
            'evolve': 'evolve',
            'help': 'help'
        }
        
        for keyword, cmd_type in system_commands.items():
            if command_lower.startswith(keyword):
                return {'type': 'system', 'command': cmd_type}
        
        # Task detection
        task_keywords = ['create', 'build', 'make', 'write', 'fix', 'update', 'add', 'implement', 'modify']
        if any(command_lower.startswith(kw) for kw in task_keywords):
            # Determine task type
            if any(word in command_lower for word in ['html', 'css', 'web', 'page', 'game', 'frontend']):
                return {'type': 'task', 'agent': 'web_architect', 'task': command}
            elif any(word in command_lower for word in ['python', 'script', 'agent', 'backend', 'api']):
                return {'type': 'task', 'agent': 'feature_architect', 'task': command}
            else:
                return {'type': 'task', 'agent': 'auto', 'task': command}
        
        # Default to chat
        return {'type': 'chat'}
    
    def _handle_chat(self, message: str) -> AgentResult:
        """Handle a chat message"""
        # Add to conversation history
        self.conversation.add_message("user", message)
        
        # Get recent context
        context = self.conversation.get_context_window(max_tokens=2000)
        context_str = "\n".join([f"{m['role']}: {m['content']}" for m in context[-5:]])
        
        # Generate response
        prompt = f"""Recent conversation:
{context_str}

User's message: {message}

Respond helpfully. If the user is asking you to do something, explain what you'll do and which agent you'll use.
If it's a complex task, break it down into steps.
If you need more information, ask for it."""
        
        result = self.ai_service.generate(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            temperature=0.7
        )
        
        if result.success:
            # Add response to history
            self.conversation.add_message("assistant", result.text)
            
            return AgentResult(
                success=True,
                data={"response": result.text},
                message=result.text
            )
        else:
            return AgentResult(
                success=False,
                error="Could not generate response"
            )
    
    def _handle_task(self, command: str, analysis: Dict[str, Any]) -> AgentResult:
        """Handle a task request"""
        agent_name = analysis.get('agent', 'auto')
        
        # Auto-detect agent if needed
        if agent_name == 'auto':
            # Use TaskDecomposer to analyze
            decomp_result = self.agents.task_decomposer.run(command)
            if decomp_result.success and decomp_result.data:
                plan = decomp_result.data.get('plan')
                if plan and plan.subtasks:
                    agent_name = plan.subtasks[0].agent.lower().replace('architect', '_architect')
        
        # Route to agent
        if 'web' in agent_name:
            result = self.agents.web_architect.run(command)
        elif 'feature' in agent_name or 'python' in agent_name:
            result = self.agents.feature_architect.run(command)
        elif 'optimizer' in agent_name:
            result = self.agents.system_optimizer.run()
        else:
            # Default to feature architect
            result = self.agents.feature_architect.run(command)
        
        # Log result
        if result.success:
            self.conversation.add_message("assistant", f"✅ Task completed: {result.message}")
        else:
            self.conversation.add_message("assistant", f"❌ Task failed: {result.error}")
        
        return result
    
    def _handle_system_command(self, command: str, analysis: Dict[str, Any]) -> AgentResult:
        """Handle a system command"""
        cmd = analysis.get('command', '')
        
        if cmd == 'status':
            return self._get_system_status()
        elif cmd == 'start_autonomous':
            return self._start_autonomous_mode()
        elif cmd == 'stop_autonomous':
            return self._stop_autonomous_mode()
        elif cmd == 'pause':
            self.mode = OrchestratorMode.PAUSED
            return AgentResult(success=True, message="System paused")
        elif cmd == 'resume':
            self.mode = OrchestratorMode.AUTONOMOUS if self.running else OrchestratorMode.IDLE
            return AgentResult(success=True, message="System resumed")
        elif cmd == 'publish':
            return self.agents.git_publisher.run()
        elif cmd == 'optimize':
            return self.agents.system_optimizer.run()
        elif cmd == 'evolve':
            return self.agents.evolutionary.run()
        elif cmd == 'help':
            return self._get_help()
        else:
            return AgentResult(success=False, error=f"Unknown command: {cmd}")
    
    def _get_system_status(self) -> AgentResult:
        """Get current system status"""
        status = {
            "mode": self.mode.value,
            "cycle_count": self.cycle_count,
            "ai_service": self.ai_service.get_status(),
            "agents": {
                name: getattr(self.agents, name).get_status()
                for name in ['feature_architect', 'web_architect', 'github_listener', 
                            'git_publisher', 'evolutionary', 'system_optimizer']
            },
            "last_cycle": self.last_cycle_time.isoformat() if self.last_cycle_time else None,
            "health_score": self.state.get("health_score", 100)
        }
        
        return AgentResult(
            success=True,
            data=status,
            message=f"System {self.mode.value} | Cycles: {self.cycle_count} | Health: {status['health_score']}%"
        )
    
    def _get_help(self) -> AgentResult:
        """Get help information"""
        help_text = """
🤖 **AI Content Lab - Available Commands**

**System Commands:**
- `status` - Show system status
- `start` - Start autonomous mode
- `stop` - Stop autonomous mode
- `pause` - Pause operations
- `resume` - Resume operations
- `publish` - Publish changes to GitHub
- `optimize` - Run code optimization
- `evolve` - Generate improvement proposals

**Task Commands:**
- `create/build/make [description]` - Create something new
- `fix [description]` - Fix an issue
- `update [description]` - Update existing code

**Examples:**
- "Create a Python script that monitors CPU usage"
- "Build a web dashboard for system status"
- "Fix the error handling in ai_service.py"
- "Optimize the code in src/autonomous_agents/"

**Chat:**
Just type naturally to have a conversation!
"""
        return AgentResult(
            success=True,
            data={"help": help_text},
            message=help_text
        )
    
    def _start_autonomous_mode(self) -> AgentResult:
        """Start autonomous improvement cycle"""
        if self.running:
            return AgentResult(success=False, error="Already running")
        
        self.running = True
        self.mode = OrchestratorMode.AUTONOMOUS
        self.state.set("status", "autonomous")
        
        self.log_info("Starting autonomous mode...")
        
        return AgentResult(
            success=True,
            message="Autonomous mode started. The system will now monitor GitHub issues and propose improvements."
        )
    
    def _stop_autonomous_mode(self) -> AgentResult:
        """Stop autonomous mode"""
        self.running = False
        self.mode = OrchestratorMode.IDLE
        self.state.set("status", "idle")
        
        return AgentResult(
            success=True,
            message="Autonomous mode stopped."
        )
    
    def run_improvement_cycle(self) -> AgentResult:
        """
        Run one improvement cycle
        
        This is the main autonomous loop iteration:
        1. Check for GitHub issues
        2. Process any new tasks
        3. Run evolutionary improvements
        4. Publish changes
        """
        self.log_info(f"Starting improvement cycle #{self.cycle_count + 1}")
        
        results = []
        
        try:
            # 1. Check for GitHub issues
            self.log_info("Checking GitHub issues...")
            github_result = self.agents.github_listener.run()
            
            if github_result.success and github_result.data:
                tasks = github_result.data.get('tasks', [])
                
                for task in tasks:
                    task_result = self._process_github_task(task)
                    results.append(task_result)
            
            # 2. Run evolutionary improvement (if no tasks)
            if not results:
                self.log_info("No tasks found, running evolution...")
                evo_result = self.agents.evolutionary.run()
                results.append(evo_result)
            
            # 3. Publish changes
            self.log_info("Publishing changes...")
            publish_result = self.agents.git_publisher.run()
            results.append(publish_result)
            
            # Update cycle count
            self.cycle_count += 1
            self.state.set("cycle_count", self.cycle_count)
            self.last_cycle_time = datetime.now()
            
            # Calculate success rate
            success_count = sum(1 for r in results if r.success)
            
            self.log_success(f"Cycle #{self.cycle_count} complete: {success_count}/{len(results)} successful")
            
            return AgentResult(
                success=True,
                data={
                    "cycle": self.cycle_count,
                    "results": results,
                    "success_rate": success_count / len(results) if results else 1.0
                },
                message=f"Cycle #{self.cycle_count} complete"
            )
            
        except Exception as e:
            self.log_error(f"Cycle failed: {e}", e)
            self.state.increment("error_count")
            
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def _process_github_task(self, task: GitHubTask) -> AgentResult:
        """Process a task from GitHub"""
        self.log_info(f"Processing task: {task.title}")
        
        # Route based on task type
        if task.task_type == "WEB":
            result = self.agents.web_architect.run(task.body or task.title)
        elif task.task_type == "SYSTEM":
            result = self.agents.feature_architect.run(task.body or task.title)
        elif task.task_type == "RESEARCH":
            # For now, handle research as a chat
            result = self._handle_chat(f"Research: {task.body or task.title}")
        else:
            result = self.agents.feature_architect.run(task.body or task.title)
        
        # Update GitHub issue
        status = "success" if result.success else "failed"
        message = result.message if result.success else result.error
        
        self.agents.github_listener.update_issue_status(
            issue_number=task.issue.number,
            status=status,
            message=message or "Task processed",
            close=result.success
        )
        
        return result
    
    async def run_autonomous_loop(self, interval: Optional[int] = None):
        """
        Run the autonomous improvement loop
        
        Args:
            interval: Seconds between cycles (default from settings)
        """
        interval = interval or self.settings.cycle_interval
        
        self.log_info(f"Starting autonomous loop (interval: {interval}s)")
        self.running = True
        self.mode = OrchestratorMode.AUTONOMOUS
        
        while self.running:
            if self.mode == OrchestratorMode.PAUSED:
                await asyncio.sleep(5)
                continue
            
            try:
                self.run_improvement_cycle()
            except Exception as e:
                self.log_error(f"Loop error: {e}", e)
                
                # Check if we need to restart (Phoenix Protocol)
                if self._should_restart():
                    self.log_warning("Phoenix Protocol: Restarting system...")
                    self._trigger_restart()
            
            # Wait for next cycle
            await asyncio.sleep(interval)
        
        self.mode = OrchestratorMode.IDLE
        self.log_info("Autonomous loop stopped")
    
    def _should_restart(self) -> bool:
        """Check if system should restart (Phoenix Protocol)"""
        # Check if any src files were modified recently
        # This would trigger a restart to load new code
        return False  # Simplified for now
    
    def _trigger_restart(self):
        """Trigger system restart"""
        self.state.save()
        self.log_warning("Triggering restart...")
        sys.exit(0)  # Will be restarted by keep_alive.sh
    
    def chat(self, message: str) -> str:
        """
        Simple chat interface
        
        Args:
            message: User message
        
        Returns:
            Assistant response
        """
        result = self.run(message)
        
        if result.success:
            return result.data.get('response', result.message)
        else:
            return f"Error: {result.error}"
    
    def process_command(self, command: str) -> AgentResult:
        """Alias for execute"""
        return self.run(command)
