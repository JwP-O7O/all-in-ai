"""
DependencyManager - Auto-Healing Package Manager
Automatically installs missing dependencies and manages package versions
"""

import sys
from pathlib import Path
_src_path = str(Path(__file__).parent.parent.parent)
if _src_path not in sys.path:
    sys.path.insert(0, _src_path)

import subprocess
import sys
import re
from pathlib import Path
from typing import List, Dict, Optional, Set
from dataclasses import dataclass

from loguru import logger

from autonomous_agents.base_agent import BaseAgent, AgentResult
from utils.config import Paths


@dataclass
class PackageInfo:
    """Information about a Python package"""
    name: str
    version: Optional[str] = None
    required_by: Optional[str] = None
    installed: bool = False


class DependencyManager(BaseAgent):
    """
    DependencyManager Agent
    
    Role: Package Manager
    Responsibility: Auto-install missing dependencies
    
    Features:
    - Detect missing imports
    - Auto-install packages
    - Version management
    - Requirements.txt updates
    """
    
    # Mapping of import names to pip package names
    IMPORT_TO_PACKAGE = {
        "cv2": "opencv-python",
        "PIL": "Pillow",
        "sklearn": "scikit-learn",
        "yaml": "pyyaml",
        "bs4": "beautifulsoup4",
        "dotenv": "python-dotenv",
        "google.generativeai": "google-generativeai",
    }
    
    def __init__(self):
        super().__init__("DependencyManager")
        self.requirements_file = Paths.ROOT / "requirements.txt"
        self.installed_packages: Set[str] = set()
        self._load_installed_packages()
    
    def _load_installed_packages(self):
        """Load list of installed packages"""
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "list", "--format=freeze"],
                capture_output=True,
                text=True
            )
            
            for line in result.stdout.strip().split('\n'):
                if '==' in line:
                    package = line.split('==')[0].lower()
                    self.installed_packages.add(package)
                    
        except Exception as e:
            self.log_warning(f"Could not load installed packages: {e}")
    
    def execute(self, package_name: Optional[str] = None) -> AgentResult:
        """
        Install a package or scan for missing dependencies
        
        Args:
            package_name: Optional specific package to install
        
        Returns:
            AgentResult with installation details
        """
        if package_name:
            return self._install_package(package_name)
        else:
            return self._scan_and_install_missing()
    
    def _install_package(self, package_name: str) -> AgentResult:
        """Install a specific package"""
        self.log_info(f"Installing package: {package_name}")
        
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", package_name],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                self.installed_packages.add(package_name.lower())
                self._update_requirements(package_name)
                
                self.log_success(f"Installed: {package_name}")
                
                return AgentResult(
                    success=True,
                    data={"package": package_name},
                    message=f"Successfully installed {package_name}"
                )
            else:
                return AgentResult(
                    success=False,
                    error=f"Failed to install {package_name}: {result.stderr}"
                )
                
        except Exception as e:
            self.log_error(f"Installation error: {e}", e)
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def _scan_and_install_missing(self) -> AgentResult:
        """Scan project files and install missing dependencies"""
        self.log_info("Scanning for missing dependencies...")
        
        missing_packages = self._find_missing_imports()
        
        if not missing_packages:
            return AgentResult(
                success=True,
                data={"missing": []},
                message="All dependencies are satisfied"
            )
        
        self.log_info(f"Found {len(missing_packages)} missing package(s)")
        
        installed = []
        failed = []
        
        for package in missing_packages:
            result = self._install_package(package.name)
            if result.success:
                installed.append(package.name)
            else:
                failed.append(package.name)
        
        return AgentResult(
            success=len(failed) == 0,
            data={
                "installed": installed,
                "failed": failed
            },
            message=f"Installed {len(installed)} package(s), {len(failed)} failed"
        )
    
    def _find_missing_imports(self) -> List[PackageInfo]:
        """Find missing imports in project files"""
        missing = []
        seen_imports = set()
        
        # Scan Python files
        for py_file in Paths.SRC.rglob('*.py'):
            imports = self._extract_imports(py_file)
            
            for imp in imports:
                if imp in seen_imports:
                    continue
                seen_imports.add(imp)
                
                # Get package name
                package_name = self.IMPORT_TO_PACKAGE.get(imp, imp)
                
                # Check if installed
                if package_name.lower() not in self.installed_packages:
                    # Verify it's actually missing
                    if not self._is_stdlib(imp) and not self._can_import(imp):
                        missing.append(PackageInfo(
                            name=package_name,
                            required_by=str(py_file)
                        ))
        
        return missing
    
    def _extract_imports(self, file_path: Path) -> List[str]:
        """Extract import statements from a Python file"""
        imports = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Match import statements
            import_pattern = r'^(?:from\s+(\S+)|import\s+(\S+))'
            
            for match in re.finditer(import_pattern, content, re.MULTILINE):
                module = match.group(1) or match.group(2)
                # Get top-level module
                top_module = module.split('.')[0]
                imports.append(top_module)
                
        except Exception:
            pass
        
        return imports
    
    def _is_stdlib(self, module_name: str) -> bool:
        """Check if module is part of standard library"""
        stdlib_modules = {
            'os', 'sys', 'json', 're', 'time', 'datetime', 'pathlib',
            'typing', 'dataclasses', 'enum', 'abc', 'collections',
            'functools', 'itertools', 'operator', 'contextlib',
            'asyncio', 'threading', 'multiprocessing', 'subprocess',
            'socket', 'http', 'urllib', 'email', 'html', 'xml',
            'sqlite3', 'csv', 'pickle', 'shelve', 'dbm',
            'hashlib', 'hmac', 'secrets', 'random',
            'math', 'statistics', 'decimal', 'fractions',
            'logging', 'warnings', 'traceback', 'inspect',
            'unittest', 'doctest', 'pdb', 'profile',
            'tempfile', 'shutil', 'glob', 'fnmatch',
            'io', 'struct', 'codecs', 'base64',
            'copy', 'pprint', 'textwrap', 'difflib',
            'ast', 'dis', 'token', 'tokenize',
            'argparse', 'getopt', 'configparser',
            'platform', 'ctypes', 'importlib'
        }
        return module_name in stdlib_modules
    
    def _can_import(self, module_name: str) -> bool:
        """Check if a module can be imported"""
        try:
            __import__(module_name)
            return True
        except ImportError:
            return False
    
    def _update_requirements(self, package_name: str):
        """Update requirements.txt with new package"""
        try:
            # Get installed version
            result = subprocess.run(
                [sys.executable, "-m", "pip", "show", package_name],
                capture_output=True,
                text=True
            )
            
            version = None
            for line in result.stdout.split('\n'):
                if line.startswith('Version:'):
                    version = line.split(':')[1].strip()
                    break
            
            # Read current requirements
            requirements = set()
            if self.requirements_file.exists():
                with open(self.requirements_file, 'r') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            requirements.add(line.split('==')[0].split('>=')[0])
            
            # Add new package if not present
            if package_name.lower() not in {r.lower() for r in requirements}:
                with open(self.requirements_file, 'a') as f:
                    if version:
                        f.write(f"\n{package_name}>={version}")
                    else:
                        f.write(f"\n{package_name}")
                
                self.log_info(f"Added {package_name} to requirements.txt")
                
        except Exception as e:
            self.log_warning(f"Could not update requirements.txt: {e}")
    
    def install_from_requirements(self) -> AgentResult:
        """Install all packages from requirements.txt"""
        if not self.requirements_file.exists():
            return AgentResult(
                success=False,
                error="requirements.txt not found"
            )
        
        self.log_info("Installing from requirements.txt...")
        
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", str(self.requirements_file)],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                self._load_installed_packages()  # Refresh
                return AgentResult(
                    success=True,
                    message="All requirements installed"
                )
            else:
                return AgentResult(
                    success=False,
                    error=result.stderr
                )
                
        except Exception as e:
            return AgentResult(
                success=False,
                error=str(e)
            )
    
    def check_and_heal(self, import_error: ImportError) -> AgentResult:
        """
        Handle an ImportError by installing the missing package
        
        Args:
            import_error: The ImportError exception
        
        Returns:
            AgentResult with installation status
        """
        # Extract module name from error
        error_str = str(import_error)
        
        # Try to find module name
        match = re.search(r"No module named '(\S+)'", error_str)
        if match:
            module_name = match.group(1).split('.')[0]
            package_name = self.IMPORT_TO_PACKAGE.get(module_name, module_name)
            
            self.log_info(f"Auto-healing: Installing {package_name}")
            return self._install_package(package_name)
        
        return AgentResult(
            success=False,
            error="Could not determine missing package"
        )
