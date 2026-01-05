"""
AI Service - Gemini API integration with key rotation and retry logic
Provides intelligent text generation for all agents
"""

import time
import asyncio
from typing import List, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum

import google.generativeai as genai
from loguru import logger

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

from utils.config import get_settings
from utils.memory import get_long_term_memory


class ModelType(Enum):
    """Available Gemini models"""
    FLASH = "gemini-2.0-flash-exp"
    FLASH_15 = "gemini-1.5-flash"
    PRO = "gemini-1.5-pro"


@dataclass
class GenerationResult:
    """Result of text generation"""
    success: bool
    text: str
    model_used: str
    tokens_used: int
    error: Optional[str] = None


class AIService:
    """
    AI Service with Gemini API integration
    Features:
    - Multiple API key rotation
    - Automatic retry with exponential backoff
    - Model fallback
    - Response caching
    - Error recovery
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.api_keys = self.settings.gemini_api_keys
        self.current_key_index = 0
        self.model_candidates = [
            ModelType.FLASH.value,
            ModelType.FLASH_15.value,
            ModelType.PRO.value,
        ]
        self.active_model: Optional[str] = None
        self.online = False
        self.max_retries = 3
        self.memory = get_long_term_memory()
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 0.5  # seconds
        
        # Initialize
        self._initialize()
    
    def _initialize(self):
        """Initialize the AI service"""
        if not self.api_keys:
            logger.warning("No Gemini API keys configured")
            return
        
        try:
            genai.configure(api_key=self.api_keys[self.current_key_index])
            self.online = True
            self.active_model = self.model_candidates[0]
            logger.info(f"AI Service initialized with model: {self.active_model}")
        except Exception as e:
            logger.error(f"Failed to initialize AI Service: {e}")
            self.online = False
    
    def _rotate_key(self):
        """Rotate to the next API key"""
        if len(self.api_keys) <= 1:
            return False
        
        self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
        try:
            genai.configure(api_key=self.api_keys[self.current_key_index])
            logger.info(f"Rotated to API key #{self.current_key_index + 1}")
            return True
        except Exception as e:
            logger.error(f"Failed to rotate API key: {e}")
            return False
    
    def _rate_limit(self):
        """Apply rate limiting between requests"""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.min_request_interval:
            time.sleep(self.min_request_interval - elapsed)
        self.last_request_time = time.time()
    
    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 8192,
        stop_sequences: Optional[List[str]] = None
    ) -> GenerationResult:
        """
        Generate text from prompt
        
        Args:
            prompt: The input prompt
            system_instruction: Optional system instruction for the model
            temperature: Creativity level (0.0 - 1.0)
            max_tokens: Maximum output tokens
            stop_sequences: Optional stop sequences
        
        Returns:
            GenerationResult with success status and generated text
        """
        if not self.online:
            return GenerationResult(
                success=False,
                text="",
                model_used="",
                tokens_used=0,
                error="AI Service is not online"
            )
        
        last_error = None
        
        for attempt in range(self.max_retries):
            try:
                self._rate_limit()
                
                # Configure model
                generation_config = genai.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                    stop_sequences=stop_sequences or []
                )
                
                model = genai.GenerativeModel(
                    model_name=self.active_model,
                    generation_config=generation_config,
                    system_instruction=system_instruction
                )
                
                # Generate response
                response = model.generate_content(prompt)
                
                if response.text:
                    # Clean up response
                    text = self._clean_response(response.text)
                    
                    return GenerationResult(
                        success=True,
                        text=text,
                        model_used=self.active_model,
                        tokens_used=len(text.split()) * 2  # Rough estimate
                    )
                else:
                    raise ValueError("Empty response from model")
                    
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Generation attempt {attempt + 1} failed: {e}")
                
                # Handle specific errors
                if "429" in str(e) or "quota" in str(e).lower():
                    # Rate limit - rotate key
                    if not self._rotate_key():
                        time.sleep(2 ** attempt)  # Exponential backoff
                elif "403" in str(e):
                    # Key invalid - rotate
                    self._rotate_key()
                elif "500" in str(e) or "503" in str(e):
                    # Server error - wait and retry
                    time.sleep(2 ** attempt)
                else:
                    # Unknown error - try different model
                    self._try_fallback_model()
                    time.sleep(1)
        
        # Log error to memory
        self.memory.log_error("generation_failed", last_error, prompt[:500])
        
        return GenerationResult(
            success=False,
            text="",
            model_used=self.active_model or "",
            tokens_used=0,
            error=last_error
        )
    
    async def generate_async(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 8192
    ) -> GenerationResult:
        """Async version of generate"""
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.generate(prompt, system_instruction, temperature, max_tokens)
        )
    
    def _clean_response(self, text: str) -> str:
        """Clean up generated response"""
        # Remove markdown code blocks if present
        text = text.strip()
        
        # Remove common markdown artifacts
        if text.startswith("```python"):
            text = text[9:]
        elif text.startswith("```html"):
            text = text[7:]
        elif text.startswith("```javascript"):
            text = text[13:]
        elif text.startswith("```"):
            text = text[3:]
        
        if text.endswith("```"):
            text = text[:-3]
        
        return text.strip()
    
    def _try_fallback_model(self):
        """Try to use a fallback model"""
        current_index = self.model_candidates.index(self.active_model) if self.active_model in self.model_candidates else 0
        next_index = (current_index + 1) % len(self.model_candidates)
        
        if next_index != current_index:
            self.active_model = self.model_candidates[next_index]
            logger.info(f"Switched to fallback model: {self.active_model}")
    
    def generate_code(
        self,
        instruction: str,
        language: str = "python",
        existing_code: Optional[str] = None
    ) -> GenerationResult:
        """
        Generate code with specialized prompt
        
        Args:
            instruction: What code to generate
            language: Programming language
            existing_code: Optional existing code to modify
        """
        system_instruction = f"""You are an expert {language} developer.
        
RULES:
1. Return ONLY raw code. No markdown formatting, no explanations.
2. Include all necessary imports at the top.
3. Use try/except blocks for I/O and network operations.
4. Add brief docstrings to functions and classes.
5. Follow best practices and PEP 8 style guide.
"""
        
        prompt = f"TASK: {instruction}\n"
        
        if existing_code:
            prompt += f"\nEXISTING CODE TO MODIFY:\n{existing_code[:10000]}\n"
            prompt += "\nModify the existing code to implement the task. Preserve working functionality."
        else:
            prompt += "\nWrite the complete code from scratch."
        
        prompt += f"\n\nGenerate the {language} code now:"
        
        return self.generate(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.3  # Lower temperature for code
        )
    
    def generate_html(
        self,
        instruction: str,
        existing_code: Optional[str] = None
    ) -> GenerationResult:
        """
        Generate HTML/CSS/JS with cyberpunk styling
        """
        system_instruction = """You are an expert web developer specializing in modern, beautiful web applications.

RULES:
1. Return ONLY raw HTML code. No markdown formatting.
2. Create single-file HTML applications with embedded CSS and JavaScript.
3. Use dark theme with cyberpunk/neon aesthetic (cyan #00D9FF, green #00FF88, purple #9D4EDD).
4. Make it fully functional and interactive.
5. No external dependencies - everything in one file.
6. Include smooth animations and hover effects.
"""
        
        prompt = f"TASK: {instruction}\n"
        
        if existing_code:
            prompt += f"\nEXISTING CODE:\n{existing_code[:15000]}\n"
            prompt += "\nIntegrate the new feature into the existing code."
        else:
            prompt += "\nCreate a complete single-file HTML application."
        
        prompt += "\n\nGenerate the HTML code now:"
        
        result = self.generate(
            prompt=prompt,
            system_instruction=system_instruction,
            temperature=0.5
        )
        
        # Ensure DOCTYPE
        if result.success and not result.text.strip().startswith("<!DOCTYPE"):
            result.text = "<!DOCTYPE html>\n" + result.text
        
        return result
    
    def analyze_task(self, task: str) -> Dict[str, Any]:
        """
        Analyze a task to determine required agents and approach
        """
        system_instruction = """You are a task analyzer. Analyze the given task and return a JSON object with:
- task_type: "web", "python", "system", "research", or "mixed"
- complexity: "simple", "medium", or "complex"
- required_agents: list of agent names needed
- subtasks: list of subtask descriptions if complex
- estimated_time: rough time estimate in minutes

Return ONLY valid JSON, no other text."""
        
        result = self.generate(
            prompt=f"Analyze this task:\n{task}",
            system_instruction=system_instruction,
            temperature=0.1
        )
        
        if result.success:
            try:
                import json
                return json.loads(result.text)
            except:
                pass
        
        # Default analysis
        return {
            "task_type": "python" if "python" in task.lower() else "web" if "html" in task.lower() or "web" in task.lower() else "system",
            "complexity": "medium",
            "required_agents": ["FeatureArchitect"],
            "subtasks": [task],
            "estimated_time": 5
        }
    
    def is_online(self) -> bool:
        """Check if service is online"""
        return self.online
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status"""
        return {
            "online": self.online,
            "active_model": self.active_model,
            "current_key_index": self.current_key_index,
            "total_keys": len(self.api_keys),
            "available_models": self.model_candidates
        }


# Singleton instance
_ai_service: Optional[AIService] = None


def get_ai_service() -> AIService:
    """Get or create AI service instance"""
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service
