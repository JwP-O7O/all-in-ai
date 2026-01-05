"""
Logging configuration for AI Content Lab
Uses loguru for beautiful, structured logging
"""

import sys
from pathlib import Path
from loguru import logger

from .config import Paths, get_settings


def setup_logger():
    """Configure loguru logger with file and console output"""
    settings = get_settings()
    
    # Remove default handler
    logger.remove()
    
    # Console handler with colors
    log_format = (
        "<green>{time:HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{extra[agent]}</cyan> | "
        "<level>{message}</level>"
    )
    
    logger.add(
        sys.stderr,
        format=log_format,
        level=settings.log_level,
        colorize=True,
        filter=lambda record: "agent" in record["extra"]
    )
    
    # Simple format for messages without agent
    simple_format = (
        "<green>{time:HH:mm:ss}</green> | "
        "<level>{level: <8}</level> | "
        "<level>{message}</level>"
    )
    
    logger.add(
        sys.stderr,
        format=simple_format,
        level=settings.log_level,
        colorize=True,
        filter=lambda record: "agent" not in record["extra"]
    )
    
    # File handler for persistent logs
    log_file = Paths.DATA / "logs" / "ai_content_lab.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {extra[agent]} | {message}",
        level="DEBUG",
        rotation="10 MB",
        retention="7 days",
        compression="zip",
        filter=lambda record: record["extra"].get("agent", "SYSTEM")
    )
    
    return logger


def get_agent_logger(agent_name: str):
    """Get a logger bound to a specific agent"""
    return logger.bind(agent=agent_name)


# Initialize logger on import
setup_logger()
