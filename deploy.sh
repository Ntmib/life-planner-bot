#!/bin/bash
# Deploy Life Planner Bot to Beget VPS
# Usage: SSH_KEY=~/.ssh/agent_control_ed25519 ./deploy.sh

set -e

VPS_HOST="${BEGET_HOST}"
VPS_USER="root"
SSH_KEY="${SSH_KEY:-$HOME/.ssh/agent_control_ed25519}"
REMOTE_DIR="/home/life-planner/life-planner-bot"
SERVICE_NAME="life-planner-bot"

echo "=== Deploying Life Planner Bot ==="

# Create remote directory
ssh -i "$SSH_KEY" "$VPS_USER@$VPS_HOST" "mkdir -p $REMOTE_DIR/bot/{handlers,services,middlewares,keyboards} $REMOTE_DIR/data"

# Copy files
scp -i "$SSH_KEY" -r \
    bot/ \
    requirements.txt \
    "$VPS_USER@$VPS_HOST:$REMOTE_DIR/"

# Install deps and create .env
ssh -i "$SSH_KEY" "$VPS_USER@$VPS_HOST" << 'REMOTE'
cd /home/life-planner/life-planner-bot

# Create venv if not exists
if [ ! -d venv ]; then
    python3 -m venv venv
fi

# Install deps
./venv/bin/pip install -r requirements.txt -q

# Create .env if not exists
if [ ! -f .env ]; then
    echo "BOT_TOKEN=" > .env
    echo "ADMIN_ID=" >> .env
    echo "OPENROUTER_API_KEY=" >> .env
    echo "=== FILL IN .env on server! ==="
fi

echo "=== Deploy complete ==="
REMOTE

echo "=== Done! Now set up systemd service ==="
echo "ssh -i $SSH_KEY $VPS_USER@$VPS_HOST"
echo "Then: systemctl enable --now $SERVICE_NAME"
