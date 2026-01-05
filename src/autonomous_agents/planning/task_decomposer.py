"""
TaskDecomposer - Task Analysis Agent
Breaks down complex tasks into manageable subtasks
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field

from autonomous_agents.base_agent import BaseAgent, AgentResult


@dataclass
class SubTask:
    """A subtask derived from a larger task"""
    id: int
    title: str
    description: str
    agent: str  # Which agent should handle this
    dependencies: List[int] = field(default_factory=list)  # IDs of tasks this depends on
    estimated_minutes: int = 5
    priority: int = 1  # 1 = highest


@dataclass
class TaskPlan:
    """A complete plan for executing a task"""
    original_task: str
    complexity: str  # 'simple', 'medium', 'complex'
    subtasks: List[SubTask]
    estimated_total_minutes: int
    parallel_possible: bool


class TaskDecomposer(BaseAgent):
    """
    TaskDecomposer Agent
    
    Role: Task Analyst
    Responsibility: Break down complex tasks into subtasks
    
    Features:
    - Analyzes task complexity
    - Creates execution plans
    - Identifies dependencies
    - Assigns tasks to appropriate agents
    """
    
    SYSTEM_PROMPT = """You are the TaskDecomposer, a Task Analysis Expert.

IDENTITY:
- You analyze complex tasks and break them into manageable subtasks
- You identify dependencies between subtasks
- You assign tasks to the most appropriate agents

AVAILABLE AGENTS:
- FeatureArchitect: Python code, backend, system scripts
- WebArchitect: HTML/CSS/JS, web apps, games
- GitHubListener: GitHub issue monitoring
- GitPublisher: Code publishing to GitHub
- EvolutionaryAgent: Improvement proposals
- SystemOptimizer: Code optimization
- FileSystemAgent: File operations

OUTPUT FORMAT (JSON):
{
    "complexity": "simple|medium|complex",
    "subtasks": [
        {
            "id": 1,
            "title": "Short task title",
            "description": "Detailed description",
            "agent": "AgentName",
            "dependencies": [],
            "estimated_minutes": 5,
            "priority": 1
        }
    ],
    "parallel_possible": true,
    "estimated_total_minutes": 15
}

RULES:
1. Simple tasks (1-2 subtasks): Can be done in one step
2. Medium tasks (3-5 subtasks): Require multiple steps
3. Complex tasks (6+ subtasks): Need careful planning
4. Always consider dependencies
5. Assign to the most appropriate agent
6. Be realistic with time estimates"""
    
    def __init__(self):
        super().__init__("TaskDecomposer")
    
    def execute(self, task: str, context: Optional[str] = None) -> AgentResult:
        """
        Decompose a task into subtasks
        
        Args:
            task: The task description
            context: Optional additional context
        
        Returns:
            AgentResult with TaskPlan
        """
        self.log_info(f"Analyzing task: {task[:80]}...")
        
        # Check if AI service is available
        if not self.ai_service.is_online():
            return AgentResult(
                success=False,
                error="AI service is not available"
            )
        
        # Generate task plan
        plan = self._generate_plan(task, context)
        
        if plan:
            self.log_success(f"Created plan with {len(plan.subtasks)} subtask(s)")
            
            return AgentResult(
                success=True,
                data={"plan": plan},
                message=f"Task decomposed into {len(plan.subtasks)} subtasks ({plan.complexity})"
            )
        else:
            return AgentResult(
                success=False,
                error="Could not decompose task"
            )
    
    def _generate_plan(self, task: str, context: Optional[str]) -> Optional[TaskPlan]:
        """Generate a task plan"""
        prompt = f"""Analyze and decompose this task:

TASK: {task}

{f'CONTEXT: {context}' if context else ''}

Break this down into specific, actionable subtasks.
Assign each subtask to the most appropriate agent.
Consider dependencies between subtasks.

Return ONLY valid JSON following the specified format."""
        
        result = self.ai_service.generate(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            temperature=0.3
        )
        
        if not result.success:
            return None
        
        # Parse JSON response
        try:
            import json
            data = json.loads(result.text)
            
            subtasks = []
            for st in data.get('subtasks', []):
                subtasks.append(SubTask(
                    id=st.get('id', len(subtasks) + 1),
                    title=st.get('title', ''),
                    description=st.get('description', ''),
                    agent=st.get('agent', 'FeatureArchitect'),
                    dependencies=st.get('dependencies', []),
                    estimated_minutes=st.get('estimated_minutes', 5),
                    priority=st.get('priority', 1)
                ))
            
            return TaskPlan(
                original_task=task,
                complexity=data.get('complexity', 'medium'),
                subtasks=subtasks,
                estimated_total_minutes=data.get('estimated_total_minutes', sum(st.estimated_minutes for st in subtasks)),
                parallel_possible=data.get('parallel_possible', False)
            )
            
        except json.JSONDecodeError:
            # Create simple plan for non-JSON response
            return self._create_simple_plan(task)
    
    def _create_simple_plan(self, task: str) -> TaskPlan:
        """Create a simple single-task plan"""
        # Determine agent based on keywords
        task_lower = task.lower()
        
        if any(word in task_lower for word in ['html', 'css', 'web', 'page', 'game', 'ui', 'frontend']):
            agent = 'WebArchitect'
        elif any(word in task_lower for word in ['optimize', 'refactor', 'improve', 'performance']):
            agent = 'SystemOptimizer'
        elif any(word in task_lower for word in ['github', 'issue', 'publish', 'commit']):
            agent = 'GitPublisher'
        else:
            agent = 'FeatureArchitect'
        
        return TaskPlan(
            original_task=task,
            complexity='simple',
            subtasks=[
                SubTask(
                    id=1,
                    title=task[:100],
                    description=task,
                    agent=agent,
                    estimated_minutes=10,
                    priority=1
                )
            ],
            estimated_total_minutes=10,
            parallel_possible=False
        )
    
    def decompose(self, task: str, context: Optional[str] = None) -> AgentResult:
        """Alias for execute"""
        return self.run(task, context)
    
    def get_execution_order(self, plan: TaskPlan) -> List[List[SubTask]]:
        """
        Get the execution order for subtasks, grouped by parallel execution
        
        Returns:
            List of lists, where each inner list can be executed in parallel
        """
        if not plan.subtasks:
            return []
        
        # Build dependency graph
        completed = set()
        remaining = {st.id: st for st in plan.subtasks}
        execution_order = []
        
        while remaining:
            # Find tasks with satisfied dependencies
            ready = []
            for task_id, task in remaining.items():
                if all(dep in completed for dep in task.dependencies):
                    ready.append(task)
            
            if not ready:
                # Circular dependency or error - just add remaining
                ready = list(remaining.values())
            
            # Sort by priority
            ready.sort(key=lambda x: x.priority)
            
            execution_order.append(ready)
            
            # Mark as completed
            for task in ready:
                completed.add(task.id)
                del remaining[task.id]
        
        return execution_order
