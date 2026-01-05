"""
GitPublisher - Output Mechanism Agent
Publishes code changes to GitHub repository
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import os
import subprocess
from pathlib import Path
from typing import List, Optional
from dataclasses import dataclass
from datetime import datetime

from loguru import logger

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import get_settings, Paths


@dataclass
class FileChange:
    """Represents a file change to be committed"""
    path: str
    operation: str  # 'add', 'modify', 'delete'
    content: Optional[str] = None


class GitPublisher(BaseAgent):
    """
    GitPublisher Agent
    
    Role: Output Mechanism
    Responsibility: Publish code changes to GitHub
    
    Features:
    - Commits and pushes changes
    - Creates meaningful commit messages
    - Handles merge conflicts
    - Supports rollback
    """
    
    def __init__(self):
        super().__init__("GitPublisher")
        self.settings = get_settings()
        self.repo_path = Paths.ROOT
        self._ensure_git_configured()
    
    def _ensure_git_configured(self):
        """Ensure git is configured with credentials"""
        try:
            # Check if git is initialized
            git_dir = self.repo_path / ".git"
            if not git_dir.exists():
                self.log_warning("Git not initialized in project directory")
                return
            
            # Configure git user if not set
            result = subprocess.run(
                ["git", "config", "user.email"],
                cwd=self.repo_path,
                capture_output=True,
                text=True
            )
            
            if not result.stdout.strip():
                subprocess.run(
                    ["git", "config", "user.email", "ai-content-lab@manus.ai"],
                    cwd=self.repo_path
                )
                subprocess.run(
                    ["git", "config", "user.name", "AI Content Lab"],
                    cwd=self.repo_path
                )
                self.log_info("Configured git user")
            
            # Set up credential helper for GitHub token
            if self.settings.github_token:
                # Use token in remote URL
                self._configure_remote_with_token()
                
        except Exception as e:
            self.log_warning(f"Git configuration issue: {e}")
    
    def _configure_remote_with_token(self):
        """Configure remote URL with GitHub token"""
        if not self.settings.github_repo:
            return
        
        try:
            # Get current remote
            result = subprocess.run(
                ["git", "remote", "get-url", "origin"],
                cwd=self.repo_path,
                capture_output=True,
                text=True
            )
            
            current_url = result.stdout.strip()
            
            # Check if token already in URL
            if self.settings.github_token in current_url:
                return
            
            # Create new URL with token
            new_url = f"https://{self.settings.github_token}@github.com/{self.settings.github_repo}.git"
            
            subprocess.run(
                ["git", "remote", "set-url", "origin", new_url],
                cwd=self.repo_path
            )
            
        except Exception as e:
            self.log_warning(f"Could not configure remote: {e}")
    
    def execute(self, commit_message: Optional[str] = None, files: Optional[List[str]] = None) -> AgentResult:
        """
        Publish changes to GitHub
        
        Args:
            commit_message: Optional custom commit message
            files: Optional list of specific files to commit
        
        Returns:
            AgentResult with commit details
        """
        self.log_info("Publishing changes to GitHub...")
        
        try:
            # Check for changes
            status = self._get_git_status()
            
            if not status['has_changes']:
                self.log_info("No changes to publish")
                return AgentResult(
                    success=True,
                    data={"status": "no_changes"},
                    message="No changes to publish"
                )
            
            # Stage files
            if files:
                for file in files:
                    self._run_git(["add", file])
            else:
                self._run_git(["add", "-A"])
            
            # Generate commit message if not provided
            if not commit_message:
                commit_message = self._generate_commit_message(status)
            
            # Commit
            self._run_git(["commit", "-m", commit_message])
            
            # Pull with rebase to avoid conflicts
            pull_result = self._run_git(["pull", "--rebase", "origin", "main"], check=False)
            
            if pull_result.returncode != 0:
                # Handle conflicts
                if "conflict" in pull_result.stderr.lower():
                    self.log_warning("Merge conflict detected, attempting resolution...")
                    self._handle_merge_conflict()
                else:
                    self.log_warning(f"Pull failed: {pull_result.stderr}")
            
            # Push
            push_result = self._run_git(["push", "origin", "main"])
            
            if push_result.returncode == 0:
                self.log_success(f"Published: {commit_message}")
                
                return AgentResult(
                    success=True,
                    data={
                        "commit_message": commit_message,
                        "files_changed": status['changed_files']
                    },
                    message=f"Published {len(status['changed_files'])} file(s)"
                )
            else:
                return AgentResult(
                    success=False,
                    error=f"Push failed: {push_result.stderr}"
                )
                
        except Exception as e:
            self.log_error(f"Failed to publish: {e}", e)
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def _run_git(self, args: List[str], check: bool = True) -> subprocess.CompletedProcess:
        """Run a git command"""
        result = subprocess.run(
            ["git"] + args,
            cwd=self.repo_path,
            capture_output=True,
            text=True
        )
        
        if check and result.returncode != 0:
            self.log_warning(f"Git command failed: git {' '.join(args)}")
            self.log_warning(f"Error: {result.stderr}")
        
        return result
    
    def _get_git_status(self) -> dict:
        """Get current git status"""
        result = self._run_git(["status", "--porcelain"])
        
        lines = result.stdout.strip().split('\n') if result.stdout.strip() else []
        
        changed_files = []
        for line in lines:
            if line:
                status = line[:2]
                file_path = line[3:]
                changed_files.append({
                    'status': status.strip(),
                    'path': file_path
                })
        
        return {
            'has_changes': len(changed_files) > 0,
            'changed_files': changed_files
        }
    
    def _generate_commit_message(self, status: dict) -> str:
        """Generate a meaningful commit message"""
        files = status['changed_files']
        
        if not files:
            return "🤖 AI Update"
        
        # Categorize changes
        src_changes = [f for f in files if f['path'].startswith('src/')]
        app_changes = [f for f in files if f['path'].startswith('apps/')]
        
        parts = []
        
        if src_changes:
            parts.append(f"system ({len(src_changes)} files)")
        if app_changes:
            parts.append(f"apps ({len(app_changes)} files)")
        
        if parts:
            return f"🤖 AI Update: {', '.join(parts)}"
        else:
            return f"🤖 AI Update: {len(files)} file(s) modified"
    
    def _handle_merge_conflict(self):
        """Attempt to handle merge conflicts"""
        # For now, abort and retry
        self._run_git(["rebase", "--abort"], check=False)
        
        # Stash changes
        self._run_git(["stash"])
        
        # Pull fresh
        self._run_git(["pull", "origin", "main"])
        
        # Apply stash
        self._run_git(["stash", "pop"], check=False)
    
    def rollback(self, commit_count: int = 1) -> AgentResult:
        """
        Rollback to previous commit
        
        Args:
            commit_count: Number of commits to rollback
        
        Returns:
            AgentResult with rollback status
        """
        self.log_info(f"Rolling back {commit_count} commit(s)...")
        
        try:
            # Soft reset to keep changes
            self._run_git(["reset", "--soft", f"HEAD~{commit_count}"])
            
            self.log_success(f"Rolled back {commit_count} commit(s)")
            
            return AgentResult(
                success=True,
                message=f"Rolled back {commit_count} commit(s)"
            )
            
        except Exception as e:
            self.log_error(f"Rollback failed: {e}", e)
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def create_branch(self, branch_name: str) -> AgentResult:
        """Create and switch to a new branch"""
        try:
            self._run_git(["checkout", "-b", branch_name])
            self.log_success(f"Created branch: {branch_name}")
            
            return AgentResult(
                success=True,
                message=f"Created branch: {branch_name}"
            )
        except Exception as e:
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def publish_changes(self, commit_message: Optional[str] = None) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run(commit_message)
