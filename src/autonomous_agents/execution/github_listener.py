"""
GitHubListener - Input Sensor Agent
Monitors GitHub issues for new tasks and commands
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from dataclasses import dataclass
from typing import List, Optional
from datetime import datetime

from github import Github, GithubException
from loguru import logger

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import get_settings
from utils.memory import get_system_state


@dataclass
class GitHubIssue:
    """Represents a GitHub issue"""
    id: int
    number: int
    title: str
    body: str
    state: str
    labels: List[str]
    created_at: datetime
    updated_at: datetime
    url: str


@dataclass
class GitHubTask:
    """A task derived from a GitHub issue"""
    title: str
    body: str
    issue: GitHubIssue
    task_type: str  # 'WEB', 'SYSTEM', 'RESEARCH', etc.


class GitHubListener(BaseAgent):
    """
    GitHubListener Agent
    
    Role: Input Sensor
    Responsibility: Monitor GitHub issues for new tasks
    
    Features:
    - Polls for open issues
    - Filters duplicates
    - Marks issues as in-progress
    - Updates issue status on completion
    """
    
    def __init__(self):
        super().__init__("GitHubListener")
        self.settings = get_settings()
        self.github: Optional[Github] = None
        self.repo = None
        self._initialize()
    
    def _initialize(self):
        """Initialize GitHub connection"""
        if not self.settings.github_configured:
            self.log_warning("GitHub not configured")
            return
        
        try:
            self.github = Github(self.settings.github_token)
            self.repo = self.github.get_repo(self.settings.github_repo)
            self.log_info(f"Connected to repository: {self.settings.github_repo}")
        except GithubException as e:
            self.log_error(f"Failed to connect to GitHub: {e}", e)
            self.github = None
            self.repo = None
    
    def execute(self) -> AgentResult:
        """
        Check for new GitHub issues/tasks
        
        Returns:
            AgentResult with list of new tasks
        """
        if not self.repo:
            return AgentResult(
                success=False,
                error="GitHub not configured or connection failed"
            )
        
        self.log_info("Checking for new issues...")
        
        try:
            # Get open issues
            issues = self.repo.get_issues(state='open')
            
            new_tasks: List[GitHubTask] = []
            state = get_system_state()
            
            for issue in issues:
                # Skip pull requests
                if issue.pull_request:
                    continue
                
                # Skip already processed issues
                if state.is_issue_processed(issue.id):
                    continue
                
                # Skip issues already being worked on (🤖 prefix)
                if issue.title.startswith("🤖"):
                    continue
                
                # Convert to our format
                gh_issue = GitHubIssue(
                    id=issue.id,
                    number=issue.number,
                    title=issue.title,
                    body=issue.body or "",
                    state=issue.state,
                    labels=[l.name for l in issue.labels],
                    created_at=issue.created_at,
                    updated_at=issue.updated_at,
                    url=issue.html_url
                )
                
                # Determine task type from title
                task_type = self._determine_task_type(gh_issue.title)
                
                task = GitHubTask(
                    title=gh_issue.title,
                    body=gh_issue.body,
                    issue=gh_issue,
                    task_type=task_type
                )
                
                new_tasks.append(task)
                
                # Mark as being processed
                self._mark_issue_processing(issue)
            
            if new_tasks:
                self.log_success(f"Found {len(new_tasks)} new task(s)")
                return AgentResult(
                    success=True,
                    data={"tasks": new_tasks},
                    message=f"Found {len(new_tasks)} new tasks"
                )
            else:
                self.log_info("No new tasks found")
                return AgentResult(
                    success=True,
                    data={"tasks": []},
                    message="No new tasks"
                )
                
        except GithubException as e:
            self.log_error(f"GitHub API error: {e}", e)
            return AgentResult(
                success=False,
                error=f"GitHub API error: {e}"
            )
    
    def _determine_task_type(self, title: str) -> str:
        """Determine task type from issue title"""
        title_upper = title.upper()
        
        if title_upper.startswith("WEB:"):
            return "WEB"
        elif title_upper.startswith("SYSTEM:"):
            return "SYSTEM"
        elif title_upper.startswith("RESEARCH:"):
            return "RESEARCH"
        elif title_upper.startswith("FEATURE:"):
            return "SYSTEM"
        elif title_upper.startswith("BUG:"):
            return "SYSTEM"
        else:
            # Try to infer from content
            if any(word in title.lower() for word in ['html', 'css', 'web', 'page', 'game', 'ui']):
                return "WEB"
            elif any(word in title.lower() for word in ['python', 'script', 'agent', 'api', 'backend']):
                return "SYSTEM"
            else:
                return "SYSTEM"  # Default
    
    def _mark_issue_processing(self, issue):
        """Mark an issue as being processed"""
        try:
            # Update title
            new_title = f"🤖 [WIP] {issue.title}"
            issue.edit(title=new_title)
            
            # Add comment
            issue.create_comment("🤖 **Started**\nI'm working on this task.")
            
            self.log_info(f"Marked issue #{issue.number} as in-progress")
            
        except GithubException as e:
            self.log_warning(f"Could not mark issue as processing: {e}")
    
    def update_issue_status(
        self,
        issue_number: int,
        status: str,
        message: str,
        close: bool = False
    ) -> bool:
        """
        Update issue with status
        
        Args:
            issue_number: The issue number
            status: 'success', 'failed', or 'progress'
            message: Status message
            close: Whether to close the issue
        
        Returns:
            True if successful
        """
        if not self.repo:
            return False
        
        try:
            issue = self.repo.get_issue(issue_number)
            
            # Determine emoji
            emoji = {
                'success': '✅',
                'failed': '❌',
                'progress': '🔄'
            }.get(status, '📝')
            
            # Add comment
            comment = f"{emoji} **{status.title()}**\n\n{message}"
            issue.create_comment(comment)
            
            # Close if requested
            if close and status == 'success':
                issue.edit(state='closed')
                
                # Track as processed
                state = get_system_state()
                state.add_processed_issue(issue.id)
            
            self.log_info(f"Updated issue #{issue_number}: {status}")
            return True
            
        except GithubException as e:
            self.log_error(f"Failed to update issue: {e}", e)
            return False
    
    def create_issue(
        self,
        title: str,
        body: str,
        labels: Optional[List[str]] = None
    ) -> Optional[int]:
        """
        Create a new GitHub issue
        
        Args:
            title: Issue title
            body: Issue body
            labels: Optional list of labels
        
        Returns:
            Issue number if successful, None otherwise
        """
        if not self.repo:
            return None
        
        try:
            # Check for duplicate
            existing = self.repo.get_issues(state='open')
            for issue in existing:
                if issue.title.lower() == title.lower():
                    self.log_warning(f"Duplicate issue found: {title}")
                    return None
            
            # Create issue
            issue = self.repo.create_issue(
                title=title,
                body=body,
                labels=labels or ['ai-generated']
            )
            
            self.log_success(f"Created issue #{issue.number}: {title}")
            return issue.number
            
        except GithubException as e:
            self.log_error(f"Failed to create issue: {e}", e)
            return None
    
    def check_for_orders(self) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run()
    
    def get_open_issues(self) -> List[GitHubIssue]:
        """Get all open issues"""
        if not self.repo:
            return []
        
        try:
            issues = []
            for issue in self.repo.get_issues(state='open'):
                if not issue.pull_request:
                    issues.append(GitHubIssue(
                        id=issue.id,
                        number=issue.number,
                        title=issue.title,
                        body=issue.body or "",
                        state=issue.state,
                        labels=[l.name for l in issue.labels],
                        created_at=issue.created_at,
                        updated_at=issue.updated_at,
                        url=issue.html_url
                    ))
            return issues
        except GithubException:
            return []
