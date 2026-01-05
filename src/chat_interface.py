"""
Chat Interface - Rich Terminal UI for AI Content Lab
Provides an interactive chat interface to communicate with the MasterOrchestrator
"""

import sys
import asyncio
from datetime import datetime
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.live import Live
from rich.table import Table
from rich.text import Text
from rich.prompt import Prompt
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.layout import Layout
from rich.syntax import Syntax
from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from loguru import logger

from autonomous_agents.master_orchestrator import MasterOrchestrator, OrchestratorMode
from autonomous_agents.ai_service import get_ai_service
from utils.config import Paths, get_settings
from utils.memory import get_conversation_history


class ChatInterface:
    """
    Rich Terminal Chat Interface
    
    Features:
    - Beautiful terminal UI with colors and formatting
    - Command history with arrow keys
    - Auto-suggestions from history
    - Real-time status updates
    - Markdown rendering for responses
    """
    
    def __init__(self):
        self.console = Console()
        self.orchestrator = MasterOrchestrator()
        self.ai_service = get_ai_service()
        self.settings = get_settings()
        self.conversation = get_conversation_history()
        self.running = True
        
        # Command history
        history_file = Paths.DATA / "command_history.txt"
        history_file.parent.mkdir(parents=True, exist_ok=True)
        self.session = PromptSession(
            history=FileHistory(str(history_file)),
            auto_suggest=AutoSuggestFromHistory()
        )
    
    def print_banner(self):
        """Print the welcome banner"""
        banner = """
╔═══════════════════════════════════════════════════════════════╗
║                                                               ║
║     █████╗ ██╗     ██████╗ ██████╗ ███╗   ██╗████████╗       ║
║    ██╔══██╗██║    ██╔════╝██╔═══██╗████╗  ██║╚══██╔══╝       ║
║    ███████║██║    ██║     ██║   ██║██╔██╗ ██║   ██║          ║
║    ██╔══██║██║    ██║     ██║   ██║██║╚██╗██║   ██║          ║
║    ██║  ██║██║    ╚██████╗╚██████╔╝██║ ╚████║   ██║          ║
║    ╚═╝  ╚═╝╚═╝     ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝   ╚═╝          ║
║                                                               ║
║              ██╗      █████╗ ██████╗                          ║
║              ██║     ██╔══██╗██╔══██╗                         ║
║              ██║     ███████║██████╔╝                         ║
║              ██║     ██╔══██║██╔══██╗                         ║
║              ███████╗██║  ██║██████╔╝                         ║
║              ╚══════╝╚═╝  ╚═╝╚═════╝                          ║
║                                                               ║
║         🤖 Autonomous Agent System v2.0                       ║
║         Type 'help' for commands, 'exit' to quit              ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
"""
        self.console.print(banner, style="bold cyan")
    
    def print_status(self):
        """Print current system status"""
        status = self.orchestrator._get_system_status()
        
        if not status.success:
            self.console.print("[red]Could not get status[/red]")
            return
        
        data = status.data
        
        # Create status table
        table = Table(title="System Status", show_header=True, header_style="bold magenta")
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Details", style="white")
        
        # Mode
        mode_color = {
            "idle": "yellow",
            "autonomous": "green",
            "interactive": "blue",
            "paused": "red"
        }.get(data['mode'], "white")
        table.add_row("Mode", f"[{mode_color}]{data['mode'].upper()}[/{mode_color}]", "")
        
        # AI Service
        ai_status = data['ai_service']
        ai_color = "green" if ai_status['online'] else "red"
        table.add_row(
            "AI Service",
            f"[{ai_color}]{'ONLINE' if ai_status['online'] else 'OFFLINE'}[/{ai_color}]",
            f"Model: {ai_status.get('active_model', 'N/A')}"
        )
        
        # Cycles
        table.add_row("Cycles", str(data['cycle_count']), f"Last: {data.get('last_cycle', 'Never')}")
        
        # Health
        health = data['health_score']
        health_color = "green" if health > 80 else "yellow" if health > 50 else "red"
        table.add_row("Health", f"[{health_color}]{health}%[/{health_color}]", "")
        
        self.console.print(table)
    
    def print_help(self):
        """Print help information"""
        help_md = """
# 🤖 AI Content Lab - Help

## System Commands
| Command | Description |
|---------|-------------|
| `status` | Show system status |
| `start` | Start autonomous mode |
| `stop` | Stop autonomous mode |
| `pause` | Pause operations |
| `resume` | Resume operations |
| `publish` | Publish changes to GitHub |
| `optimize` | Run code optimization |
| `evolve` | Generate improvement proposals |
| `clear` | Clear screen |
| `exit` | Exit the program |

## Task Commands
- **create/build/make** `[description]` - Create something new
- **fix** `[description]` - Fix an issue
- **update** `[description]` - Update existing code

## Examples
```
> Create a Python script that monitors disk usage
> Build a web dashboard with real-time charts
> Fix the error handling in ai_service.py
> Optimize the code in src/autonomous_agents/
```

## Tips
- Use **Tab** for auto-completion
- Use **Up/Down arrows** for command history
- Type naturally for conversation mode
"""
        self.console.print(Markdown(help_md))
    
    def print_response(self, response: str, is_error: bool = False):
        """Print a response with formatting"""
        if is_error:
            self.console.print(Panel(
                response,
                title="[red]Error[/red]",
                border_style="red"
            ))
        else:
            # Check if response contains code
            if "```" in response:
                self.console.print(Markdown(response))
            else:
                self.console.print(Panel(
                    response,
                    title="[cyan]🤖 Assistant[/cyan]",
                    border_style="cyan"
                ))
    
    def process_input(self, user_input: str) -> bool:
        """
        Process user input
        
        Returns:
            False if should exit, True otherwise
        """
        user_input = user_input.strip()
        
        if not user_input:
            return True
        
        # Handle special commands
        if user_input.lower() == 'exit' or user_input.lower() == 'quit':
            self.console.print("[yellow]Goodbye! 👋[/yellow]")
            return False
        
        if user_input.lower() == 'clear':
            self.console.clear()
            self.print_banner()
            return True
        
        if user_input.lower() == 'status':
            self.print_status()
            return True
        
        if user_input.lower() == 'help':
            self.print_help()
            return True
        
        # Process through orchestrator
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console,
            transient=True
        ) as progress:
            task = progress.add_task("Processing...", total=None)
            
            result = self.orchestrator.run(user_input)
            
            progress.remove_task(task)
        
        # Display result
        if result.success:
            response = result.data.get('response', result.message) if result.data else result.message
            self.print_response(response)
        else:
            self.print_response(result.error or "Unknown error", is_error=True)
        
        return True
    
    async def run_async(self):
        """Run the chat interface asynchronously"""
        self.print_banner()
        self.print_status()
        self.console.print()
        
        while self.running:
            try:
                # Get user input
                user_input = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.session.prompt(
                        [('class:prompt', '> ')],
                        style=None
                    )
                )
                
                # Process input
                if not self.process_input(user_input):
                    break
                    
            except KeyboardInterrupt:
                self.console.print("\n[yellow]Use 'exit' to quit[/yellow]")
            except EOFError:
                break
            except Exception as e:
                self.console.print(f"[red]Error: {e}[/red]")
    
    def run(self):
        """Run the chat interface"""
        self.print_banner()
        self.print_status()
        self.console.print()
        
        while self.running:
            try:
                # Get user input
                user_input = self.session.prompt(
                    [('class:prompt', '> ')],
                    style=None
                )
                
                # Process input
                if not self.process_input(user_input):
                    break
                    
            except KeyboardInterrupt:
                self.console.print("\n[yellow]Use 'exit' to quit[/yellow]")
            except EOFError:
                break
            except Exception as e:
                self.console.print(f"[red]Error: {e}[/red]")


def main():
    """Main entry point"""
    interface = ChatInterface()
    
    # Check for command line arguments
    if len(sys.argv) > 1:
        # Single command mode
        command = " ".join(sys.argv[1:])
        interface.process_input(command)
    else:
        # Interactive mode
        interface.run()


if __name__ == "__main__":
    main()
