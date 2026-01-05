"""
FileSystemAgent - Safe File Operations Agent
Handles all file system operations with backup and rollback support
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import os
import shutil
from pathlib import Path
from typing import Optional, List
from datetime import datetime
from dataclasses import dataclass

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import Paths


@dataclass
class FileOperation:
    """Represents a file operation"""
    operation: str  # 'create', 'update', 'delete', 'move', 'copy'
    source_path: str
    target_path: Optional[str] = None
    content: Optional[str] = None
    backup_path: Optional[str] = None


class FileSystemAgent(BaseAgent):
    """
    FileSystemAgent
    
    Role: File Operations Manager
    Responsibility: Safe file operations with backup/rollback
    
    Features:
    - Automatic backups before modifications
    - Rollback support
    - Safe delete (moves to trash)
    - Directory management
    """
    
    def __init__(self):
        super().__init__("FileSystemAgent")
        self.backup_dir = Paths.DATA / "backups"
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.operation_history: List[FileOperation] = []
    
    def execute(self, operation: str, path: str, **kwargs) -> AgentResult:
        """
        Execute a file operation
        
        Args:
            operation: 'read', 'write', 'delete', 'move', 'copy', 'list'
            path: Target path
            **kwargs: Additional arguments (content, target_path, etc.)
        
        Returns:
            AgentResult with operation result
        """
        self.log_info(f"Executing {operation} on: {path}")
        
        try:
            if operation == 'read':
                return self._read_file(path)
            elif operation == 'write':
                return self._write_file(path, kwargs.get('content', ''))
            elif operation == 'delete':
                return self._delete_file(path)
            elif operation == 'move':
                return self._move_file(path, kwargs.get('target_path'))
            elif operation == 'copy':
                return self._copy_file(path, kwargs.get('target_path'))
            elif operation == 'list':
                return self._list_directory(path)
            else:
                return AgentResult(
                    success=False,
                    error=f"Unknown operation: {operation}"
                )
        except Exception as e:
            self.log_error(f"File operation failed: {e}", e)
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def _read_file(self, path: str) -> AgentResult:
        """Read file content"""
        file_path = Path(path)
        
        if not file_path.exists():
            return AgentResult(
                success=False,
                error=f"File not found: {path}"
            )
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return AgentResult(
                success=True,
                data={'content': content, 'path': str(file_path)},
                message=f"Read {len(content)} characters"
            )
        except UnicodeDecodeError:
            # Try binary read
            with open(file_path, 'rb') as f:
                content = f.read()
            
            return AgentResult(
                success=True,
                data={'content': content, 'path': str(file_path), 'binary': True},
                message=f"Read {len(content)} bytes (binary)"
            )
    
    def _write_file(self, path: str, content: str) -> AgentResult:
        """Write content to file with backup"""
        file_path = Path(path)
        
        # Create backup if file exists
        backup_path = None
        if file_path.exists():
            backup_path = self._create_backup(file_path)
        
        # Create directory if needed
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write content
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Track operation
        self.operation_history.append(FileOperation(
            operation='write',
            source_path=str(file_path),
            content=content,
            backup_path=backup_path
        ))
        
        self.log_success(f"Wrote {len(content)} characters to {file_path}")
        
        return AgentResult(
            success=True,
            data={'path': str(file_path), 'backup': backup_path},
            message=f"File written: {file_path.name}"
        )
    
    def _delete_file(self, path: str) -> AgentResult:
        """Delete file (move to backup)"""
        file_path = Path(path)
        
        if not file_path.exists():
            return AgentResult(
                success=False,
                error=f"File not found: {path}"
            )
        
        # Create backup (safe delete)
        backup_path = self._create_backup(file_path)
        
        # Remove original
        if file_path.is_dir():
            shutil.rmtree(file_path)
        else:
            file_path.unlink()
        
        # Track operation
        self.operation_history.append(FileOperation(
            operation='delete',
            source_path=str(file_path),
            backup_path=backup_path
        ))
        
        self.log_success(f"Deleted (backed up): {file_path}")
        
        return AgentResult(
            success=True,
            data={'path': str(file_path), 'backup': backup_path},
            message=f"File deleted: {file_path.name}"
        )
    
    def _move_file(self, source: str, target: Optional[str]) -> AgentResult:
        """Move file to new location"""
        if not target:
            return AgentResult(
                success=False,
                error="Target path required for move operation"
            )
        
        source_path = Path(source)
        target_path = Path(target)
        
        if not source_path.exists():
            return AgentResult(
                success=False,
                error=f"Source not found: {source}"
            )
        
        # Create target directory if needed
        target_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Move file
        shutil.move(str(source_path), str(target_path))
        
        # Track operation
        self.operation_history.append(FileOperation(
            operation='move',
            source_path=str(source_path),
            target_path=str(target_path)
        ))
        
        self.log_success(f"Moved: {source_path} -> {target_path}")
        
        return AgentResult(
            success=True,
            data={'source': str(source_path), 'target': str(target_path)},
            message=f"File moved to: {target_path.name}"
        )
    
    def _copy_file(self, source: str, target: Optional[str]) -> AgentResult:
        """Copy file to new location"""
        if not target:
            return AgentResult(
                success=False,
                error="Target path required for copy operation"
            )
        
        source_path = Path(source)
        target_path = Path(target)
        
        if not source_path.exists():
            return AgentResult(
                success=False,
                error=f"Source not found: {source}"
            )
        
        # Create target directory if needed
        target_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Copy file or directory
        if source_path.is_dir():
            shutil.copytree(str(source_path), str(target_path))
        else:
            shutil.copy2(str(source_path), str(target_path))
        
        self.log_success(f"Copied: {source_path} -> {target_path}")
        
        return AgentResult(
            success=True,
            data={'source': str(source_path), 'target': str(target_path)},
            message=f"File copied to: {target_path.name}"
        )
    
    def _list_directory(self, path: str) -> AgentResult:
        """List directory contents"""
        dir_path = Path(path)
        
        if not dir_path.exists():
            return AgentResult(
                success=False,
                error=f"Directory not found: {path}"
            )
        
        if not dir_path.is_dir():
            return AgentResult(
                success=False,
                error=f"Not a directory: {path}"
            )
        
        items = []
        for item in dir_path.iterdir():
            items.append({
                'name': item.name,
                'type': 'directory' if item.is_dir() else 'file',
                'size': item.stat().st_size if item.is_file() else None,
                'modified': datetime.fromtimestamp(item.stat().st_mtime).isoformat()
            })
        
        return AgentResult(
            success=True,
            data={'path': str(dir_path), 'items': items},
            message=f"Found {len(items)} items"
        )
    
    def _create_backup(self, file_path: Path) -> str:
        """Create a backup of a file"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"{file_path.name}.{timestamp}.bak"
        backup_path = self.backup_dir / backup_name
        
        if file_path.is_dir():
            shutil.copytree(str(file_path), str(backup_path))
        else:
            shutil.copy2(str(file_path), str(backup_path))
        
        self.log_info(f"Created backup: {backup_path}")
        return str(backup_path)
    
    def rollback_last(self) -> AgentResult:
        """Rollback the last operation"""
        if not self.operation_history:
            return AgentResult(
                success=False,
                error="No operations to rollback"
            )
        
        last_op = self.operation_history.pop()
        
        try:
            if last_op.operation == 'write' and last_op.backup_path:
                # Restore from backup
                shutil.copy2(last_op.backup_path, last_op.source_path)
                self.log_success(f"Rolled back write: {last_op.source_path}")
                
            elif last_op.operation == 'delete' and last_op.backup_path:
                # Restore deleted file
                shutil.copy2(last_op.backup_path, last_op.source_path)
                self.log_success(f"Restored deleted file: {last_op.source_path}")
                
            elif last_op.operation == 'move':
                # Move back
                shutil.move(last_op.target_path, last_op.source_path)
                self.log_success(f"Rolled back move: {last_op.target_path} -> {last_op.source_path}")
            
            return AgentResult(
                success=True,
                message=f"Rolled back {last_op.operation} operation"
            )
            
        except Exception as e:
            self.log_error(f"Rollback failed: {e}", e)
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def cleanup_backups(self, max_age_days: int = 7) -> AgentResult:
        """Clean up old backups"""
        cutoff = datetime.now().timestamp() - (max_age_days * 86400)
        removed = 0
        
        for backup in self.backup_dir.iterdir():
            if backup.stat().st_mtime < cutoff:
                if backup.is_dir():
                    shutil.rmtree(backup)
                else:
                    backup.unlink()
                removed += 1
        
        self.log_info(f"Cleaned up {removed} old backup(s)")
        
        return AgentResult(
            success=True,
            data={'removed': removed},
            message=f"Removed {removed} old backups"
        )
