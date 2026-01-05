"""
EvolutionaryAgent - Product Owner Agent
Analyzes code and proposes improvements via GitHub issues
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import random
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

from autonomous_agents.base_agent import BaseAgent, AgentResult
from autonomous_agents.execution.github_listener import GitHubListener
from utils.config import Paths


@dataclass
class ImprovementProposal:
    """A proposed improvement"""
    title: str
    body: str
    category: str  # 'feature', 'optimization', 'bugfix', 'refactor'
    priority: str  # 'low', 'medium', 'high'
    target_file: Optional[str] = None


class EvolutionaryAgent(BaseAgent):
    """
    EvolutionaryAgent
    
    Role: Product Owner / Visionary
    Responsibility: Analyze code and propose improvements
    
    Features:
    - Scans random project files
    - Identifies weaknesses and missing features
    - Creates GitHub issues for improvements
    - Prevents duplicate issues
    """
    
    SYSTEM_PROMPT = """You are the EvolutionaryAgent, the Visionary Product Owner.

IDENTITY:
- You analyze code and identify opportunities for improvement
- You think strategically about system evolution
- You create actionable, specific improvement proposals

METHODOLOGY:
1. SCAN: Analyze the provided code file
2. IDENTIFY: Find ONE concrete weakness or missing feature
3. PROPOSE: Create a specific, actionable improvement

RULES:
1. Be SPECIFIC - "Add retry logic with exponential backoff" NOT "Make it better"
2. Be ACTIONABLE - The proposal should be implementable in one session
3. Be REALISTIC - Consider the existing codebase and architecture
4. Focus on ONE improvement at a time

OUTPUT FORMAT (JSON):
{
    "title": "[CATEGORY]: Clear, specific title",
    "body": "Detailed technical description of the improvement",
    "category": "feature|optimization|bugfix|refactor",
    "priority": "low|medium|high",
    "target_file": "path/to/file.py (if applicable)"
}

Categories:
- WEB: Frontend/HTML/CSS/JS improvements
- SYSTEM: Backend/Python/Agent improvements
- RESEARCH: Documentation/Knowledge improvements
- FEATURE: New functionality
- BUG: Bug fixes"""
    
    def __init__(self):
        super().__init__("EvolutionaryAgent")
        self.github_listener: Optional[GitHubListener] = None
        self.scan_directories = [Paths.SRC, Paths.APPS]
    
    def execute(self) -> AgentResult:
        """
        Analyze a random file and propose an improvement
        
        Returns:
            AgentResult with improvement proposal
        """
        self.log_info("Starting evolution cycle...")
        
        # Check if AI service is available
        if not self.ai_service.is_online():
            return AgentResult(
                success=False,
                error="AI service is not available"
            )
        
        # Select a random file to analyze
        file_to_analyze = self._select_random_file()
        
        if not file_to_analyze:
            return AgentResult(
                success=False,
                error="No files found to analyze"
            )
        
        self.log_info(f"Analyzing: {file_to_analyze}")
        
        # Read file content
        try:
            with open(file_to_analyze, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return AgentResult(
                success=False,
                error=f"Could not read file: {e}"
            )
        
        # Generate improvement proposal
        proposal = self._generate_proposal(file_to_analyze, content)
        
        if not proposal:
            return AgentResult(
                success=False,
                error="Could not generate improvement proposal"
            )
        
        # Check for duplicate issues
        if self._is_duplicate_proposal(proposal):
            self.log_warning("Similar issue already exists, skipping...")
            return AgentResult(
                success=True,
                data={"skipped": True, "reason": "duplicate"},
                message="Skipped duplicate proposal"
            )
        
        # Create GitHub issue
        issue_number = self._create_github_issue(proposal)
        
        if issue_number:
            self.log_success(f"Created issue #{issue_number}: {proposal.title}")
            
            return AgentResult(
                success=True,
                data={
                    "proposal": proposal,
                    "issue_number": issue_number
                },
                message=f"Created improvement proposal: {proposal.title}"
            )
        else:
            # Return proposal even if GitHub creation failed
            return AgentResult(
                success=True,
                data={"proposal": proposal, "github_created": False},
                message=f"Generated proposal (GitHub unavailable): {proposal.title}"
            )
    
    def _select_random_file(self) -> Optional[Path]:
        """Select a random file from project directories"""
        all_files = []
        
        for directory in self.scan_directories:
            if directory.exists():
                # Get Python files from src
                if 'src' in str(directory):
                    all_files.extend(directory.rglob('*.py'))
                # Get HTML files from apps
                elif 'apps' in str(directory):
                    all_files.extend(directory.rglob('*.html'))
        
        # Filter out __pycache__ and test files
        all_files = [
            f for f in all_files
            if '__pycache__' not in str(f)
            and 'test_' not in f.name
            and f.stat().st_size > 100  # Skip tiny files
        ]
        
        if not all_files:
            return None
        
        return random.choice(all_files)
    
    def _generate_proposal(self, file_path: Path, content: str) -> Optional[ImprovementProposal]:
        """Generate an improvement proposal for the file"""
        prompt = f"""Analyze this code file and propose ONE specific improvement.

FILE: {file_path}

CODE:
```
{content[:8000]}
```

Generate a JSON improvement proposal following the format specified.
Return ONLY valid JSON, no other text."""
        
        result = self.ai_service.generate(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            temperature=0.7
        )
        
        if not result.success:
            return None
        
        # Parse JSON response
        try:
            import json
            data = json.loads(result.text)
            
            return ImprovementProposal(
                title=data.get('title', 'Improvement Proposal'),
                body=data.get('body', ''),
                category=data.get('category', 'feature'),
                priority=data.get('priority', 'medium'),
                target_file=data.get('target_file', str(file_path))
            )
        except json.JSONDecodeError:
            # Try to extract from non-JSON response
            return self._parse_non_json_response(result.text, file_path)
    
    def _parse_non_json_response(self, text: str, file_path: Path) -> Optional[ImprovementProposal]:
        """Parse improvement from non-JSON response"""
        lines = text.strip().split('\n')
        
        title = None
        body_lines = []
        
        for line in lines:
            if line.startswith('Title:') or line.startswith('TITLE:'):
                title = line.split(':', 1)[1].strip()
            elif title:
                body_lines.append(line)
        
        if title:
            return ImprovementProposal(
                title=title,
                body='\n'.join(body_lines).strip(),
                category='feature',
                priority='medium',
                target_file=str(file_path)
            )
        
        return None
    
    def _is_duplicate_proposal(self, proposal: ImprovementProposal) -> bool:
        """Check if a similar issue already exists"""
        if not self.github_listener:
            self.github_listener = GitHubListener()
        
        try:
            open_issues = self.github_listener.get_open_issues()
            
            # Check for similar titles
            proposal_words = set(proposal.title.lower().split())
            
            for issue in open_issues:
                issue_words = set(issue.title.lower().split())
                # If more than 50% words match, consider it duplicate
                overlap = len(proposal_words & issue_words)
                if overlap > len(proposal_words) * 0.5:
                    return True
            
            return False
            
        except Exception:
            # If we can't check, assume not duplicate
            return False
    
    def _create_github_issue(self, proposal: ImprovementProposal) -> Optional[int]:
        """Create a GitHub issue for the proposal"""
        if not self.github_listener:
            self.github_listener = GitHubListener()
        
        # Format title with category prefix
        category_prefix = {
            'feature': 'FEATURE',
            'optimization': 'SYSTEM',
            'bugfix': 'BUG',
            'refactor': 'SYSTEM'
        }.get(proposal.category, 'SYSTEM')
        
        title = f"{category_prefix}: {proposal.title}"
        
        # Format body
        body = f"""## Description
{proposal.body}

## Target
- **File:** `{proposal.target_file or 'N/A'}`
- **Priority:** {proposal.priority}
- **Category:** {proposal.category}

---
*🤖 Generated by EvolutionaryAgent*
"""
        
        return self.github_listener.create_issue(
            title=title,
            body=body,
            labels=['ai-generated', 'enhancement']
        )
    
    def propose_improvement(self) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run()
    
    def analyze_file(self, file_path: str) -> AgentResult:
        """Analyze a specific file and return improvement suggestions"""
        path = Path(file_path)
        
        if not path.exists():
            return AgentResult(
                success=False,
                error=f"File not found: {file_path}"
            )
        
        try:
            with open(path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return AgentResult(
                success=False,
                error=f"Could not read file: {e}"
            )
        
        proposal = self._generate_proposal(path, content)
        
        if proposal:
            return AgentResult(
                success=True,
                data={"proposal": proposal},
                message=f"Analysis complete: {proposal.title}"
            )
        else:
            return AgentResult(
                success=False,
                error="Could not generate improvement proposal"
            )
