# 🤖 AI Content Lab - Autonomous Agent System

A fully autonomous AI agent system that can work on projects independently, monitor GitHub issues, generate code, and continuously improve itself.

## 🌟 Features

### Autonomous Agents
- **FeatureArchitect** - Senior Python Developer for backend code
- **WebArchitect** - Frontend Developer for HTML/CSS/JS applications
- **GitHubListener** - Monitors GitHub issues for new tasks
- **GitPublisher** - Publishes code changes to GitHub
- **EvolutionaryAgent** - Proposes improvements and new features
- **SystemOptimizer** - Optimizes code for performance
- **TaskDecomposer** - Breaks down complex tasks
- **FileSystemAgent** - Safe file operations with backup
- **DependencyManager** - Auto-installs missing packages
- **ErrorRecoveryAgent** - Self-healing capabilities

### Core Capabilities
- 🧠 **Gemini AI Integration** - Powered by Google's Gemini models
- 💬 **Chat Interface** - Rich terminal UI for interaction
- 🔄 **Autonomous Mode** - Runs improvement cycles automatically
- 🛡️ **Self-Healing** - Recovers from errors automatically
- 📦 **Auto Dependencies** - Installs missing packages
- 🔐 **API Key Rotation** - Multiple keys for reliability
- 💾 **Persistent Memory** - Remembers past interactions

## 🚀 Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/YOUR_USERNAME/ai-content-lab.git
cd ai-content-lab
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp config/.env.example config/.env
# Edit config/.env with your API keys
```

### 4. Run the System
```bash
# Interactive chat mode
python main.py

# Autonomous mode
python main.py --auto

# Single command
python main.py "create a Python script that monitors CPU usage"
```

## ⚙️ Configuration

Create `config/.env` with the following:

```env
# Gemini API Keys (at least one required)
GEMINI_API_KEY_1=your_key_here
GEMINI_API_KEY_2=optional_backup_key
GEMINI_API_KEY_3=optional_backup_key

# GitHub Configuration
GITHUB_TOKEN=your_github_token
GITHUB_REPO=username/repository

# System Settings
CYCLE_INTERVAL=1800  # Seconds between autonomous cycles
LOG_LEVEL=INFO
```

## 📖 Usage

### Chat Interface Commands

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
| `help` | Show help |
| `exit` | Exit the program |

### Task Commands

```bash
# Create something new
> create a Python script that monitors disk usage

# Build a web application
> build a dashboard with real-time charts

# Fix issues
> fix the error handling in ai_service.py

# Optimize code
> optimize the code in src/autonomous_agents/
```

### Autonomous Mode

The system can run autonomously, continuously:
1. Monitoring GitHub issues for new tasks
2. Processing tasks using appropriate agents
3. Proposing improvements to existing code
4. Publishing changes to GitHub

```bash
# Start with keep-alive (auto-restart on crashes)
./keep_alive.sh

# Or run directly
python main.py --auto
```

## 🏗️ Architecture

```
ai-content-lab/
├── main.py                 # Entry point
├── keep_alive.sh           # Auto-restart script
├── requirements.txt        # Dependencies
├── config/
│   └── .env               # Configuration
├── src/
│   ├── chat_interface.py  # Rich terminal UI
│   ├── autonomous_agents/
│   │   ├── ai_service.py      # Gemini integration
│   │   ├── base_agent.py      # Base agent class
│   │   ├── master_orchestrator.py  # The brain
│   │   ├── execution/         # Execution agents
│   │   │   ├── feature_architect.py
│   │   │   ├── web_architect.py
│   │   │   ├── github_listener.py
│   │   │   ├── git_publisher.py
│   │   │   └── file_system_agent.py
│   │   ├── planning/          # Planning agents
│   │   │   ├── evolutionary_agent.py
│   │   │   ├── system_optimizer.py
│   │   │   └── task_decomposer.py
│   │   └── monitoring/        # Monitoring agents
│   │       ├── dependency_manager.py
│   │       └── error_recovery_agent.py
│   └── utils/
│       ├── config.py          # Configuration
│       ├── logger.py          # Logging
│       └── memory.py          # Persistent memory
├── data/                  # Runtime data
│   ├── system_state.json
│   ├── memory.db
│   └── logs/
└── apps/                  # Generated web apps
```

## 🔧 Agent Details

### FeatureArchitect
Writes Python code with:
- Proper error handling (try/except)
- Loguru logging
- Type hints
- Docstrings
- Syntax validation

### WebArchitect
Creates web applications with:
- Cyberpunk/Neon aesthetic
- Dark theme
- Single-file HTML/CSS/JS
- No external dependencies
- Mobile-responsive design

### MasterOrchestrator
Coordinates all agents:
- Routes tasks to appropriate agents
- Manages autonomous cycles
- Handles chat interactions
- Implements Phoenix Protocol (restart on code changes)

## 🛡️ Self-Healing Features

### Automatic Recovery
- **ImportError** → Installs missing packages
- **FileNotFoundError** → Creates missing files
- **ConnectionError** → Retries with backoff
- **SyntaxError** → AI-assisted fixing

### Phoenix Protocol
When code in `src/` is modified, the system:
1. Saves current state
2. Triggers restart
3. Loads new code
4. Continues operation

## 📊 GitHub Integration

### Issue Processing
Issues are routed based on title prefix:
- `WEB:` → WebArchitect
- `SYSTEM:` → FeatureArchitect
- `RESEARCH:` → Research handling
- `FEATURE:` → FeatureArchitect
- `BUG:` → FeatureArchitect

### Automatic Updates
- Issues are marked as "🤖 [WIP]" when processing
- Comments are added with progress
- Issues are closed on completion

## 🔑 API Keys

### Getting a Gemini API Key
1. Go to [Google AI Studio](https://aistudio.google.com/)
2. Click "Get API Key"
3. Create a new key
4. Add to `config/.env`

### Getting a GitHub Token
1. Go to GitHub Settings → Developer Settings
2. Personal Access Tokens → Generate new token
3. Select scopes: `repo`, `workflow`
4. Add to `config/.env`

## 🤝 Contributing

Contributions are welcome! The system can even help you:
```bash
> create a new agent that does X
```

## 📝 License

MIT License - See LICENSE file

## 🙏 Acknowledgments

- Google Gemini for AI capabilities
- Loguru for beautiful logging
- Rich for terminal UI
- The original ai-content-lab project for inspiration
