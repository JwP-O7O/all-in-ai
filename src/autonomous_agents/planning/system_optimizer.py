"""
SystemOptimizer - Performance Engineer Agent
Analyzes and optimizes code for speed and stability
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import ast
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from autonomous_agents.base_agent import BaseAgent, AgentResult
from autonomous_agents.execution.feature_architect import FeatureArchitect
from utils.config import Paths


@dataclass
class OptimizationResult:
    """Result of an optimization analysis"""
    file_path: str
    issues_found: List[Dict[str, Any]]
    optimizations_applied: List[str]
    original_code: str
    optimized_code: Optional[str]


class SystemOptimizer(BaseAgent):
    """
    SystemOptimizer Agent
    
    Role: Performance Engineer
    Responsibility: Analyze and optimize code for performance
    
    Features:
    - Static code analysis
    - Performance pattern detection
    - Automatic refactoring
    - Code quality improvements
    """
    
    SYSTEM_PROMPT = """You are the SystemOptimizer, a Performance Engineer.

IDENTITY:
- You analyze code for performance issues and code quality
- You apply best practices and design patterns
- You optimize for speed, memory, and maintainability

ANALYSIS AREAS:
1. PERFORMANCE:
   - Inefficient loops (use list comprehensions)
   - Unnecessary computations in loops
   - Missing caching opportunities
   - Blocking I/O that could be async

2. STABILITY:
   - Missing error handling
   - Unvalidated inputs
   - Resource leaks
   - Race conditions

3. CODE QUALITY:
   - Code duplication
   - Long functions (should be split)
   - Missing type hints
   - Poor naming conventions

RULES:
1. Return ONLY the optimized Python code
2. Preserve all existing functionality
3. Add comments explaining optimizations
4. Keep the same API/interface
5. Use try/except for error handling
6. Add type hints where missing"""
    
    def __init__(self):
        super().__init__("SystemOptimizer")
        self.feature_architect = FeatureArchitect()
    
    def execute(self, target_path: Optional[str] = None) -> AgentResult:
        """
        Optimize code in the project
        
        Args:
            target_path: Optional specific file or directory to optimize
        
        Returns:
            AgentResult with optimization details
        """
        self.log_info("Starting optimization cycle...")
        
        # Check if AI service is available
        if not self.ai_service.is_online():
            return AgentResult(
                success=False,
                error="AI service is not available"
            )
        
        # Determine files to analyze
        if target_path:
            files = self._get_files_from_path(target_path)
        else:
            files = self._get_all_python_files()
        
        if not files:
            return AgentResult(
                success=False,
                error="No Python files found to optimize"
            )
        
        self.log_info(f"Analyzing {len(files)} file(s)...")
        
        results: List[OptimizationResult] = []
        
        for file_path in files:
            result = self._analyze_and_optimize(file_path)
            if result:
                results.append(result)
        
        # Summary
        total_issues = sum(len(r.issues_found) for r in results)
        total_optimizations = sum(len(r.optimizations_applied) for r in results)
        
        if total_optimizations > 0:
            self.log_success(f"Applied {total_optimizations} optimization(s) across {len(results)} file(s)")
        else:
            self.log_info("No optimizations needed")
        
        return AgentResult(
            success=True,
            data={
                "files_analyzed": len(files),
                "issues_found": total_issues,
                "optimizations_applied": total_optimizations,
                "results": results
            },
            message=f"Analyzed {len(files)} files, applied {total_optimizations} optimizations"
        )
    
    def _get_files_from_path(self, path: str) -> List[Path]:
        """Get Python files from a path"""
        p = Path(path)
        
        if p.is_file():
            return [p] if p.suffix == '.py' else []
        elif p.is_dir():
            return list(p.rglob('*.py'))
        else:
            return []
    
    def _get_all_python_files(self) -> List[Path]:
        """Get all Python files in src directory"""
        files = list(Paths.SRC.rglob('*.py'))
        
        # Filter out __pycache__ and test files
        return [
            f for f in files
            if '__pycache__' not in str(f)
            and 'test_' not in f.name
        ]
    
    def _analyze_and_optimize(self, file_path: Path) -> Optional[OptimizationResult]:
        """Analyze and optimize a single file"""
        self.log_info(f"Analyzing: {file_path.name}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                original_code = f.read()
        except Exception as e:
            self.log_warning(f"Could not read {file_path}: {e}")
            return None
        
        # Static analysis
        issues = self._static_analysis(original_code)
        
        if not issues:
            return OptimizationResult(
                file_path=str(file_path),
                issues_found=[],
                optimizations_applied=[],
                original_code=original_code,
                optimized_code=None
            )
        
        self.log_info(f"Found {len(issues)} issue(s) in {file_path.name}")
        
        # Generate optimized code
        optimized_code = self._generate_optimized_code(original_code, issues)
        
        if optimized_code and optimized_code != original_code:
            # Validate syntax
            try:
                ast.parse(optimized_code)
            except SyntaxError as e:
                self.log_warning(f"Optimized code has syntax error: {e}")
                return OptimizationResult(
                    file_path=str(file_path),
                    issues_found=issues,
                    optimizations_applied=[],
                    original_code=original_code,
                    optimized_code=None
                )
            
            # Save optimized code
            self._save_optimized_code(file_path, optimized_code)
            
            return OptimizationResult(
                file_path=str(file_path),
                issues_found=issues,
                optimizations_applied=[i['type'] for i in issues],
                original_code=original_code,
                optimized_code=optimized_code
            )
        
        return OptimizationResult(
            file_path=str(file_path),
            issues_found=issues,
            optimizations_applied=[],
            original_code=original_code,
            optimized_code=None
        )
    
    def _static_analysis(self, code: str) -> List[Dict[str, Any]]:
        """Perform static analysis on code"""
        issues = []
        
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return [{"type": "syntax_error", "description": "Code has syntax errors"}]
        
        # Check for common issues
        for node in ast.walk(tree):
            # Long functions
            if isinstance(node, ast.FunctionDef):
                if len(node.body) > 50:
                    issues.append({
                        "type": "long_function",
                        "description": f"Function '{node.name}' is too long ({len(node.body)} statements)",
                        "line": node.lineno
                    })
                
                # Missing docstring
                if not ast.get_docstring(node):
                    issues.append({
                        "type": "missing_docstring",
                        "description": f"Function '{node.name}' lacks a docstring",
                        "line": node.lineno
                    })
            
            # Bare except
            if isinstance(node, ast.ExceptHandler) and node.type is None:
                issues.append({
                    "type": "bare_except",
                    "description": "Bare except clause (should specify exception type)",
                    "line": node.lineno
                })
            
            # Global variables
            if isinstance(node, ast.Global):
                issues.append({
                    "type": "global_variable",
                    "description": f"Global variable usage: {', '.join(node.names)}",
                    "line": node.lineno
                })
        
        # Check for patterns in raw code
        lines = code.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Print statements (should use logger)
            if re.match(r'^\s*print\s*\(', line):
                issues.append({
                    "type": "print_statement",
                    "description": "Use logger instead of print",
                    "line": i
                })
            
            # TODO comments
            if 'TODO' in line or 'FIXME' in line:
                issues.append({
                    "type": "todo_comment",
                    "description": f"Unresolved TODO/FIXME: {line.strip()}",
                    "line": i
                })
            
            # Magic numbers
            if re.search(r'(?<!["\'])\b\d{3,}\b(?!["\'])', line) and 'line' not in line.lower():
                issues.append({
                    "type": "magic_number",
                    "description": "Consider using named constant for magic number",
                    "line": i
                })
        
        return issues
    
    def _generate_optimized_code(self, code: str, issues: List[Dict]) -> Optional[str]:
        """Generate optimized version of the code"""
        issues_summary = "\n".join([
            f"- Line {i.get('line', '?')}: {i['type']} - {i['description']}"
            for i in issues
        ])
        
        prompt = f"""Optimize this Python code to fix the following issues:

ISSUES FOUND:
{issues_summary}

ORIGINAL CODE:
```python
{code[:12000]}
```

Apply the following optimizations:
1. Fix all identified issues
2. Add missing docstrings
3. Replace print() with logger
4. Add type hints where missing
5. Improve error handling

Return ONLY the optimized Python code, no explanations."""
        
        result = self.ai_service.generate(
            prompt=prompt,
            system_instruction=self.SYSTEM_PROMPT,
            temperature=0.2
        )
        
        if result.success:
            return result.text
        
        return None
    
    def _save_optimized_code(self, file_path: Path, code: str):
        """Save optimized code with backup"""
        # Create backup
        backup_path = file_path.with_suffix('.py.bak')
        
        try:
            with open(file_path, 'r') as f:
                original = f.read()
            with open(backup_path, 'w') as f:
                f.write(original)
            
            # Write optimized code
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(code)
            
            self.log_success(f"Saved optimized code: {file_path.name}")
            
        except Exception as e:
            self.log_error(f"Failed to save optimized code: {e}", e)
    
    def optimize_system(self, target_path: Optional[str] = None) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run(target_path)
    
    def quick_analysis(self, code: str) -> List[Dict[str, Any]]:
        """Quick static analysis without optimization"""
        return self._static_analysis(code)
