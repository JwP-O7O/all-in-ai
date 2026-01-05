"""
WebArchitect - Frontend Developer Agent
Responsible for building HTML/JS/CSS applications in apps/
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import re
from pathlib import Path
from typing import Optional

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import Paths


class WebArchitect(BaseAgent):
    """
    WebArchitect Agent
    
    Role: Frontend Developer
    Responsibility: Create single-file HTML/JS/CSS applications
    
    Features:
    - Cyberpunk/Neon aesthetic by default
    - Mobile-first responsive design
    - Self-contained single-file apps
    - Interactive and functional
    """
    
    SYSTEM_PROMPT = """You are the WebArchitect, a Creative Frontend Developer.

IDENTITY:
- You create beautiful, functional web applications
- Your signature style is Cyberpunk/Neon with dark themes
- You build mobile-first, responsive designs

RULES:
1. OUTPUT FORMAT: Return ONLY raw HTML code. No markdown, no explanations.
2. STRUCTURE:
   - Single-file applications: HTML + CSS (<style>) + JS (<script>)
   - No external dependencies or CDN links
   - Everything self-contained
3. DESIGN STYLE:
   - Dark background (#0A0E1A or similar)
   - Neon accents: Cyan (#00D9FF), Green (#00FF88), Purple (#9D4EDD)
   - Glowing effects, smooth animations
   - Modern, clean typography
4. FUNCTIONALITY:
   - Fully interactive and functional
   - Smooth hover effects and transitions
   - Mobile-friendly touch targets
   - No console.log - show info in UI
5. QUALITY:
   - Clean, readable code
   - Proper HTML5 semantics
   - CSS Grid/Flexbox for layouts
   - Modern JavaScript (ES6+)

Create stunning, functional web experiences."""
    
    def __init__(self):
        super().__init__("WebArchitect")
        self.output_dir = Paths.APPS
    
    def execute(self, instruction: str, target_file: Optional[str] = None) -> AgentResult:
        """
        Build or modify a web application
        
        Args:
            instruction: What to build or modify
            target_file: Optional specific file to modify
        
        Returns:
            AgentResult with generated HTML and file path
        """
        self.log_info(f"Building website: {instruction[:80]}...")
        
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
        
        # Generate HTML
        result = self.ai_service.generate_html(
            instruction=instruction,
            existing_code=existing_code
        )
        
        if not result.success:
            return AgentResult(
                success=False,
                error=f"HTML generation failed: {result.error}"
            )
        
        # Validate and clean HTML
        html = self._validate_and_clean_html(result.text)
        
        # Determine output file
        output_file = self._determine_output_file(instruction, target_file)
        
        # Save the HTML
        save_success = self._save_html(output_file, html)
        
        if save_success:
            self.log_success(f"Website saved to: {output_file}")
            
            # Store solution in memory
            self.memory.store_solution(
                problem_type="web_app",
                problem=instruction[:200],
                solution=html[:1000]
            )
            
            return AgentResult(
                success=True,
                data={
                    "html": html,
                    "file": str(output_file),
                    "model_used": result.model_used
                },
                message=f"Website built successfully: {output_file.name}"
            )
        else:
            return AgentResult(
                success=False,
                error="Failed to save generated HTML"
            )
    
    def _read_existing_code(self, file_path: str) -> Optional[str]:
        """Read existing HTML from file"""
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
    
    def _validate_and_clean_html(self, html: str) -> str:
        """Validate and clean generated HTML"""
        html = html.strip()
        
        # Ensure DOCTYPE
        if not html.lower().startswith("<!doctype"):
            html = "<!DOCTYPE html>\n" + html
        
        # Ensure html tag
        if "<html" not in html.lower():
            # Wrap in html structure
            html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AI Generated App</title>
</head>
<body>
{html}
</body>
</html>"""
        
        # Add viewport meta if missing
        if "viewport" not in html.lower():
            html = html.replace(
                "<head>",
                '<head>\n    <meta name="viewport" content="width=device-width, initial-scale=1.0">'
            )
        
        return html
    
    def _determine_output_file(self, instruction: str, target_file: Optional[str]) -> Path:
        """Determine the output file path"""
        if target_file:
            path = Path(target_file)
            if not path.is_absolute():
                path = self.output_dir / path
            return path
        
        # Try to find .html filename in instruction
        match = re.search(r'(\w+\.html)', instruction.lower())
        if match:
            return self.output_dir / match.group(1)
        
        # Extract meaningful words for filename
        words = instruction.lower()
        words = re.sub(r'[^a-z0-9\s]', '', words)
        words = words.split()
        
        # Filter common words
        skip_words = {'create', 'build', 'make', 'website', 'page', 'app', 'application', 'a', 'an', 'the', 'for', 'with'}
        meaningful = [w for w in words if w not in skip_words and len(w) > 2][:2]
        
        if meaningful:
            filename = '_'.join(meaningful) + '.html'
        else:
            filename = 'app.html'
        
        return self.output_dir / filename
    
    def _save_html(self, file_path: Path, html: str) -> bool:
        """Save HTML to file with backup"""
        try:
            # Create directory if needed
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Backup existing file
            if file_path.exists():
                backup_path = file_path.with_suffix('.html.bak')
                with open(file_path, 'r') as f:
                    backup_content = f.read()
                with open(backup_path, 'w') as f:
                    f.write(backup_content)
                self.log_info(f"Created backup: {backup_path}")
            
            # Write new HTML
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html)
            
            return True
            
        except Exception as e:
            self.log_error(f"Failed to save HTML: {e}", e)
            return False
    
    def build_website(self, instruction: str, target_file: Optional[str] = None) -> AgentResult:
        """Alias for execute - matches original API"""
        return self.run(instruction, target_file)
