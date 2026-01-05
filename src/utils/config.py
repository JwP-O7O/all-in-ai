"""
Configuration management for AI Content Lab
Loads settings from environment variables and .env file
"""

import os
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings
from loguru import logger

# Find project root and load .env
PROJECT_ROOT = Path(__file__).parent.parent.parent
ENV_FILE = PROJECT_ROOT / "config" / ".env"

if ENV_FILE.exists():
    load_dotenv(ENV_FILE)
    logger.info(f"Loaded environment from {ENV_FILE}")
else:
    # Try loading from project root
    load_dotenv(PROJECT_ROOT / ".env")


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""
    
    # Gemini API Keys
    gemini_api_key_1: str = Field(default="", alias="GEMINI_API_KEY_1")
    gemini_api_key_2: str = Field(default="", alias="GEMINI_API_KEY_2")
    gemini_api_key_3: str = Field(default="", alias="GEMINI_API_KEY_3")
    
    # GitHub Configuration
    github_token: str = Field(default="", alias="GITHUB_TOKEN")
    github_repo: str = Field(default="", alias="GITHUB_REPO")
    
    # System Configuration
    cycle_interval: int = Field(default=1800, alias="CYCLE_INTERVAL")
    max_retries: int = Field(default=3, alias="MAX_RETRIES")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    
    # Autonomous Mode Settings
    auto_publish: bool = Field(default=True, alias="AUTO_PUBLISH")
    auto_approve_minor: bool = Field(default=True, alias="AUTO_APPROVE_MINOR")
    require_approval_for_delete: bool = Field(default=True, alias="REQUIRE_APPROVAL_FOR_DELETE")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"
    
    @property
    def gemini_api_keys(self) -> List[str]:
        """Get list of configured Gemini API keys"""
        keys = [self.gemini_api_key_1, self.gemini_api_key_2, self.gemini_api_key_3]
        return [k for k in keys if k and k.strip()]
    
    @property
    def is_configured(self) -> bool:
        """Check if minimum configuration is present"""
        return len(self.gemini_api_keys) > 0
    
    @property
    def github_configured(self) -> bool:
        """Check if GitHub is configured"""
        return bool(self.github_token and self.github_repo)


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings instance"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def reload_settings() -> Settings:
    """Reload settings from environment"""
    global _settings
    _settings = Settings()
    return _settings


# Project paths
class Paths:
    """Project directory paths"""
    ROOT = PROJECT_ROOT
    SRC = PROJECT_ROOT / "src"
    AGENTS = SRC / "autonomous_agents"
    DATA = PROJECT_ROOT / "data"
    APPS = PROJECT_ROOT / "apps"
    CONFIG = PROJECT_ROOT / "config"
    TESTS = PROJECT_ROOT / "tests"
    
    # Data files
    SYSTEM_STATE = DATA / "system_state.json"
    MEMORY_DB = DATA / "memory.db"
    CONVERSATION_HISTORY = DATA / "conversation_history.json"
    
    @classmethod
    def ensure_directories(cls):
        """Create all required directories"""
        for path in [cls.DATA, cls.APPS, cls.CONFIG, cls.TESTS]:
            path.mkdir(parents=True, exist_ok=True)


# Ensure directories exist on import
Paths.ensure_directories()
