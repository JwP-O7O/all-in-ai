#!/usr/bin/env python3
"""
AI Content Lab - Autonomous Agent System
Main entry point for the application

Usage:
    python main.py              # Start interactive chat interface
    python main.py --auto       # Start autonomous mode
    python main.py --help       # Show help
    python main.py "command"    # Execute single command
"""

import sys
import os
import asyncio
import argparse
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from loguru import logger


def setup_environment():
    """Setup environment and check dependencies"""
    # Check for .env file
    env_file = Path(__file__).parent / "config" / ".env"
    if not env_file.exists():
        example_file = env_file.with_suffix('.env.example')
        if example_file.exists():
            print("⚠️  No .env file found. Please copy config/.env.example to config/.env")
            print("   and fill in your API keys.")
            print()
    
    # Create data directory
    data_dir = Path(__file__).parent / "data"
    data_dir.mkdir(exist_ok=True)
    
    # Create apps directory
    apps_dir = Path(__file__).parent / "apps"
    apps_dir.mkdir(exist_ok=True)


def check_dependencies():
    """Check and install missing dependencies"""
    try:
        from autonomous_agents.monitoring.dependency_manager import DependencyManager
        dm = DependencyManager()
        result = dm.run()
        
        if not result.success and result.data and result.data.get('failed'):
            print(f"⚠️  Some dependencies could not be installed: {result.data['failed']}")
            
    except ImportError as e:
        print(f"⚠️  Missing core dependency: {e}")
        print("   Run: pip install -r requirements.txt")
        sys.exit(1)


def run_interactive():
    """Run interactive chat interface"""
    try:
        from chat_interface import ChatInterface
        interface = ChatInterface()
        interface.run()
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        logger.error(f"Error in interactive mode: {e}")
        raise


def run_autonomous():
    """Run autonomous improvement loop"""
    try:
        from autonomous_agents.master_orchestrator import MasterOrchestrator
        
        orchestrator = MasterOrchestrator()
        
        print("🤖 Starting autonomous mode...")
        print("   Press Ctrl+C to stop")
        print()
        
        asyncio.run(orchestrator.run_autonomous_loop())
        
    except KeyboardInterrupt:
        print("\n👋 Autonomous mode stopped")
    except Exception as e:
        logger.error(f"Error in autonomous mode: {e}")
        raise


def run_single_command(command: str):
    """Execute a single command"""
    try:
        from autonomous_agents.master_orchestrator import MasterOrchestrator
        
        orchestrator = MasterOrchestrator()
        result = orchestrator.run(command)
        
        if result.success:
            print(result.data.get('response', result.message) if result.data else result.message)
        else:
            print(f"Error: {result.error}")
            
    except Exception as e:
        logger.error(f"Error executing command: {e}")
        raise


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="AI Content Lab - Autonomous Agent System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                    Start interactive chat
  python main.py --auto             Start autonomous mode
  python main.py "create a web app" Execute single command
  python main.py status             Check system status
        """
    )
    
    parser.add_argument(
        'command',
        nargs='*',
        help='Command to execute (optional)'
    )
    
    parser.add_argument(
        '--auto', '-a',
        action='store_true',
        help='Start autonomous improvement mode'
    )
    
    parser.add_argument(
        '--check', '-c',
        action='store_true',
        help='Check system health and dependencies'
    )
    
    parser.add_argument(
        '--install', '-i',
        action='store_true',
        help='Install all dependencies'
    )
    
    args = parser.parse_args()
    
    # Setup
    setup_environment()
    
    # Handle --install
    if args.install:
        print("📦 Installing dependencies...")
        os.system(f"{sys.executable} -m pip install -r requirements.txt")
        print("✅ Done!")
        return
    
    # Check dependencies
    check_dependencies()
    
    # Handle --check
    if args.check:
        from autonomous_agents.monitoring.error_recovery_agent import ErrorRecoveryAgent
        agent = ErrorRecoveryAgent()
        result = agent.run()
        
        if result.success:
            print(f"✅ System healthy (score: {result.data.get('health_score', 100)}%)")
        else:
            print(f"⚠️  Issues found:")
            for issue in result.data.get('issues', []):
                print(f"   - {issue}")
        return
    
    # Handle --auto
    if args.auto:
        run_autonomous()
        return
    
    # Handle command
    if args.command:
        command = ' '.join(args.command)
        run_single_command(command)
        return
    
    # Default: interactive mode
    run_interactive()


if __name__ == "__main__":
    main()
