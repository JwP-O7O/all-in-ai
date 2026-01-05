#!/bin/bash
#
# AI Content Lab - Keep Alive Script
# Automatically restarts the system on crashes (Phoenix Protocol)
#
# Usage:
#   ./keep_alive.sh              # Run in autonomous mode
#   ./keep_alive.sh --chat       # Run in interactive mode
#

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
MAX_RESTARTS=10
RESTART_DELAY=5
RESTART_COUNT=0
LOG_FILE="data/logs/keep_alive.log"

# Ensure log directory exists
mkdir -p "$(dirname "$LOG_FILE")"

# Log function
log() {
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo -e "${timestamp} | $1" | tee -a "$LOG_FILE"
}

# Banner
echo -e "${CYAN}"
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║           AI Content Lab - Keep Alive Service             ║"
echo "║                  Phoenix Protocol Active                   ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Parse arguments
MODE="--auto"
if [ "$1" == "--chat" ] || [ "$1" == "-c" ]; then
    MODE=""
    log "${GREEN}Starting in interactive mode${NC}"
else
    log "${GREEN}Starting in autonomous mode${NC}"
fi

# Main loop
while [ $RESTART_COUNT -lt $MAX_RESTARTS ]; do
    log "${CYAN}[PHOENIX] Starting AI Content Lab (attempt $((RESTART_COUNT + 1))/${MAX_RESTARTS})${NC}"
    
    # Run the main application
    python3 main.py $MODE
    EXIT_CODE=$?
    
    # Check exit code
    if [ $EXIT_CODE -eq 0 ]; then
        log "${GREEN}[PHOENIX] Clean shutdown${NC}"
        break
    elif [ $EXIT_CODE -eq 42 ]; then
        # Special code for planned restart (Phoenix Protocol)
        log "${YELLOW}[PHOENIX] Planned restart triggered${NC}"
        RESTART_COUNT=0  # Reset counter for planned restarts
    else
        log "${RED}[PHOENIX] Crash detected (exit code: $EXIT_CODE)${NC}"
        RESTART_COUNT=$((RESTART_COUNT + 1))
    fi
    
    # Wait before restart
    if [ $RESTART_COUNT -lt $MAX_RESTARTS ]; then
        log "${YELLOW}[PHOENIX] Restarting in ${RESTART_DELAY} seconds...${NC}"
        sleep $RESTART_DELAY
    fi
done

# Max restarts reached
if [ $RESTART_COUNT -ge $MAX_RESTARTS ]; then
    log "${RED}[PHOENIX] Maximum restarts reached. System halted.${NC}"
    log "${RED}[PHOENIX] Check logs for errors: $LOG_FILE${NC}"
    exit 1
fi

log "${GREEN}[PHOENIX] System shutdown complete${NC}"
