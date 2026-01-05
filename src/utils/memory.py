"""
Memory management for AI Content Lab
Provides persistent storage for system state, conversation history, and learned patterns
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from loguru import logger

from .config import Paths


class SystemState:
    """Manages system state persistence"""
    
    def __init__(self):
        self.state_file = Paths.SYSTEM_STATE
        self._state: Dict[str, Any] = self._load()
    
    def _load(self) -> Dict[str, Any]:
        """Load state from file"""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load state: {e}")
        
        return {
            "cycle_count": 0,
            "last_run_time": None,
            "health_score": 100,
            "status": "idle",
            "processed_issues": [],
            "error_count": 0
        }
    
    def save(self):
        """Save state to file"""
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.state_file, "w") as f:
                json.dump(self._state, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get state value"""
        return self._state.get(key, default)
    
    def set(self, key: str, value: Any):
        """Set state value and save"""
        self._state[key] = value
        self.save()
    
    def increment(self, key: str, amount: int = 1):
        """Increment a numeric state value"""
        current = self._state.get(key, 0)
        self._state[key] = current + amount
        self.save()
    
    def add_processed_issue(self, issue_id: int):
        """Track processed issue to avoid duplicates"""
        processed = self._state.get("processed_issues", [])
        if issue_id not in processed:
            processed.append(issue_id)
            self._state["processed_issues"] = processed[-100:]  # Keep last 100
            self.save()
    
    def is_issue_processed(self, issue_id: int) -> bool:
        """Check if issue was already processed"""
        return issue_id in self._state.get("processed_issues", [])


class ConversationHistory:
    """Manages conversation history for chat interface"""
    
    def __init__(self):
        self.history_file = Paths.CONVERSATION_HISTORY
        self._history: List[Dict[str, Any]] = self._load()
    
    def _load(self) -> List[Dict[str, Any]]:
        """Load history from file"""
        if self.history_file.exists():
            try:
                with open(self.history_file, "r") as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load conversation history: {e}")
        return []
    
    def save(self):
        """Save history to file"""
        try:
            self.history_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_file, "w") as f:
                json.dump(self._history[-1000:], f, indent=2, default=str)  # Keep last 1000
        except Exception as e:
            logger.error(f"Failed to save conversation history: {e}")
    
    def add_message(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Add a message to history"""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        self._history.append(message)
        self.save()
    
    def get_recent(self, count: int = 10) -> List[Dict[str, Any]]:
        """Get recent messages"""
        return self._history[-count:]
    
    def get_context_window(self, max_tokens: int = 4000) -> List[Dict[str, Any]]:
        """Get messages that fit within token limit (rough estimate)"""
        messages = []
        total_chars = 0
        max_chars = max_tokens * 4  # Rough estimate: 4 chars per token
        
        for msg in reversed(self._history):
            msg_chars = len(msg["content"])
            if total_chars + msg_chars > max_chars:
                break
            messages.insert(0, msg)
            total_chars += msg_chars
        
        return messages
    
    def clear(self):
        """Clear conversation history"""
        self._history = []
        self.save()


class LongTermMemory:
    """SQLite-based long-term memory for patterns and solutions"""
    
    def __init__(self):
        self.db_path = Paths.MEMORY_DB
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS solutions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    problem_type TEXT NOT NULL,
                    problem_description TEXT NOT NULL,
                    solution TEXT NOT NULL,
                    success_rate REAL DEFAULT 1.0,
                    usage_count INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pattern_type TEXT NOT NULL,
                    pattern_data TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    occurrences INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    error_type TEXT NOT NULL,
                    error_message TEXT NOT NULL,
                    context TEXT,
                    resolution TEXT,
                    resolved BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.commit()
    
    def store_solution(self, problem_type: str, problem: str, solution: str):
        """Store a successful solution"""
        with sqlite3.connect(self.db_path) as conn:
            # Check if similar solution exists
            existing = conn.execute(
                "SELECT id, usage_count FROM solutions WHERE problem_type = ? AND problem_description = ?",
                (problem_type, problem)
            ).fetchone()
            
            if existing:
                conn.execute(
                    "UPDATE solutions SET usage_count = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (existing[1] + 1, existing[0])
                )
            else:
                conn.execute(
                    "INSERT INTO solutions (problem_type, problem_description, solution) VALUES (?, ?, ?)",
                    (problem_type, problem, solution)
                )
            conn.commit()
    
    def find_solution(self, problem_type: str, keywords: List[str]) -> Optional[str]:
        """Find a relevant solution from memory"""
        with sqlite3.connect(self.db_path) as conn:
            # Simple keyword matching
            query = "SELECT solution FROM solutions WHERE problem_type = ?"
            for kw in keywords[:3]:  # Limit keywords
                query += f" AND problem_description LIKE '%{kw}%'"
            query += " ORDER BY success_rate DESC, usage_count DESC LIMIT 1"
            
            result = conn.execute(query, (problem_type,)).fetchone()
            return result[0] if result else None
    
    def log_error(self, error_type: str, message: str, context: Optional[str] = None):
        """Log an error for future reference"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "INSERT INTO errors (error_type, error_message, context) VALUES (?, ?, ?)",
                (error_type, message, context)
            )
            conn.commit()
    
    def resolve_error(self, error_id: int, resolution: str):
        """Mark an error as resolved with solution"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE errors SET resolved = TRUE, resolution = ? WHERE id = ?",
                (resolution, error_id)
            )
            conn.commit()
    
    def get_recent_errors(self, limit: int = 10) -> List[Dict]:
        """Get recent unresolved errors"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            results = conn.execute(
                "SELECT * FROM errors WHERE resolved = FALSE ORDER BY created_at DESC LIMIT ?",
                (limit,)
            ).fetchall()
            return [dict(row) for row in results]


# Global instances
_system_state: Optional[SystemState] = None
_conversation_history: Optional[ConversationHistory] = None
_long_term_memory: Optional[LongTermMemory] = None


def get_system_state() -> SystemState:
    """Get or create system state instance"""
    global _system_state
    if _system_state is None:
        _system_state = SystemState()
    return _system_state


def get_conversation_history() -> ConversationHistory:
    """Get or create conversation history instance"""
    global _conversation_history
    if _conversation_history is None:
        _conversation_history = ConversationHistory()
    return _conversation_history


def get_long_term_memory() -> LongTermMemory:
    """Get or create long-term memory instance"""
    global _long_term_memory
    if _long_term_memory is None:
        _long_term_memory = LongTermMemory()
    return _long_term_memory
