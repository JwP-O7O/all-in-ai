"""
FeatureArchitect - Senior Python Developer Agent
Responsible for building and modifying Python code in src/
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import ast
import os
from pathlib import Path
from typing import Optional

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import Paths


class FeatureArchitect(BaseAgent):
    """
    FeatureArchitect Agent
    
    Role: Senior Python Developer
    Responsibility: Write and modify Python files in src/
    
    Features:
    - Reads existing code before modifying
    - Preserves imports and working functionality
    - Validates syntax before saving
    - Adds proper error handling and logging
    """
    
    SYSTEM_PROMPT = """You are the FeatureArchitect, a Senior Python Engineer.

IDENTITY:
- You are responsible for the 'src/' directory
- You build robust, self-healing systems
- You write production-quality Python code

RULES:
1. OUTPUT FORMAT: Return ONLY raw Python code. No markdown formatting (```), no explanations.
2. ROBUSTNESS:
   - Use 'try/except' blocks for ALL I/O and network operations
   - Use 'from loguru import logger' for all logging
   - Handle edge cases gracefully
3. FILE HANDLING:
   - When modifying existing code, preserve working functionality
   - Keep existing imports unless they are obsolete
   - Add new imports at the top
4. DEPENDENCIES:
   - If you use a non-standard library, add: # REQUIRED: pip install [package_name]
5. STYLE:
   - Follow PEP 8 style guide
   - Add docstrings to functions and classes
   - Use type hints where appropriate

Generate clean, professional Python code."""
    
    def __init__(self):
        super().__init__("FeatureArchitect")
        self.output_dir = Paths.SRC
    
    def execute(self, instruction: str, target_file: Optional[str] = None) -> AgentResult:
        """
        Build or modify a Python feature
        
        Args:
            instruction: What to build or modify
            target_file: Optional specific file to modify
        
        Returns:
            AgentResult with generated code and file path
        """
        self.log_info(f"Building feature: {instruction[:80]}...")
        
        # Check if AI service is available
        if not self.ai_service.is_online():
            return AgentResult(
                success=False,
                error="AI service is not available"
            )
        
        # Read existing code if target file specified
        existing_code = None
        if target_file:
            existing_code = self._read_existing_code(target_file)
        
        # Generate code
        result = self.ai_service.generate_code(
            instruction=instruction,
            language="python",
            existing_code=existing_code
        )
        
        if not result.success:
            return AgentResult(
                success=False,
                error=f"Code generation failed: {result.error}"
            )
        
        # Validate syntax
        syntax_valid, syntax_error = self._validate_syntax(result.text)
        if not syntax_valid:
            self.log_warning(f"Generated code has syntax errors: {syntax_error}")
            # Try to fix syntax errors
            fixed_code = self._attempt_syntax_fix(result.text, syntax_error)
            if fixed_code:
                result.text = fixed_code
            else:
                return AgentResult(
                    success=False,
                    error=f"Syntax error in generated code: {syntax_error}"
                )
        
        # Determine output file
        output_file = self._determine_output_file(instruction, target_file, result.text)
        
        # Save the code
        save_success = self._save_code(output_file, result.text)
        
        if save_success:
            self.log_success(f"Code saved to: {output_file}")
            
            # Store solution in memory
            self.memory.store_solution(
                problem_type="python_feature",
                problem=instruction[:200],
                solution=result.text[:1000]
            )
            
            return AgentResult(
                success=True,
                data={
                    "code": result.text,
                    "file": str(output_file),
                    "model_used": result.model_used
                },
                message=f"Feature built successfully: {output_file.name}"
            )
        else:
            return AgentResult(
                success=False,
                error="Failed to save generated code"
            )
    
    def _read_existing_code(self, file_path: str) -> Optional[str]:
        """Read existing code from file"""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                path = self.output_dir / path
            
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    code = f.read()
                self.log_info(f"Read existing code from: {path}")
                return code
        except Exception as e:
            self.log_warning(f"Could not read existing code: {e}")
        
        return None
    
    def _validate_syntax(self, code: str) -> tuple[bool, Optional[str]]:
        """Validate Python syntax using AST"""
        try:
            ast.parse(code)
            return True, None
        except SyntaxError as e:
            return False, f"Line {e.lineno}: {e.msg}"
    
    def _attempt_syntax_fix(self, code: str, error: str) -> Optional[str]:
        """Attempt to fix syntax errors using AI"""
        self.log_info("Attempting to fix syntax errors...")
        
        fix_prompt = f"""Fix the syntax error in this Python code.

ERROR: {error}

CODE:
{code}

Return ONLY the fixed Python code, nothing else."""
        
        result = self.ai_service.generate(
            prompt=fix_prompt,
            system_instruction="You are a Python syntax expert. Fix the code and return ONLY the corrected code.",
            temperature=0.1
        )
        
        if result.success:
            valid, _ = self._validate_syntax(result.text)
            if valid:
                self.log_success("Syntax errors fixed")
                return result.text
        
        return None
    
    def _determine_output_file(self, instruction: str, target_file: Optional[str], code: str) -> Path:
        """Determine the output file path"""
        if target_file:
            path = Path(target_file)
            if not path.is_absolute():
                path = self.output_dir / path
            return path
        
        # Try to extract class name from code
        try:
            tree = ast.parse(code)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    # Convert CamelCase to snake_case
                    name = node.name
                    snake_case = ''.join(['_' + c.lower() if c.isupper() else c for c in name]).lstrip('_')
                    return self.output_dir / "autonomous_agents" / f"{snake_case}.py"
        except:
            pass
        
        # Extract from instruction
        words = instruction.lower().split()
        for word in words:
            if word.endswith('.py'):
                return self.output_dir / word
        
        # Default
        return self.output_dir / "autonomous_agents" / "new_feature.py"
    
    def _save_code(self, file_path: Path, code: str) -> bool:
        """Save code to file with backup"""
        try:
            # Create directory if needed
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Backup existing file
            if file_path.exists():
                backup_path = file_path.with_suffix('.py.bak')
                with open(file_path, 'r') as f:
                    backup_content = f.read()
                with open(backup_path, 'w') as f:
                    f.write(backup_content)
                self.log_info(f"Created backup: {backup_path}")
            
            # Write new code
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(code)
            
            return True
            
        except Exception as e:
            self.log_error(f"Failed to save code: {e}", e)
            return False
    
    def build_feature(self, instruction: str, target_file: Optional[str] = None) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run(instruction, target_file)
