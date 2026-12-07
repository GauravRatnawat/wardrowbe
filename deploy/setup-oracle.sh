#!/usr/bin/env bash
# Set up fresh Ubuntu ARM VM for wardrobe.
# Run as normal sudo user, not root: bash deploy/setup-oracle.sh

set -euo pipefail

if [ "$(id -u)" -eq 0 ]; then
  echo "Run as normal user with sudo, not root."
  exit 1
fi

sudo DEBIAN_FRONTEND=noninteractive apt update
sudo DEBIAN_FRONTEND=noninteractive apt upgrade -y
sudo DEBIAN_FRONTEND=noninteractive apt install -y git curl ca-certificates

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"

if [ ! -f /swapfile ]; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

if ! command -v ollama >/dev/null 2>&1; then
  curl -fsSL https://ollama.com/install.sh | sh
fi

# Ollama listen on all interfaces so Docker bridge reach it.
# Oracle security list keep 11434 closed, so internet cannot.
sudo mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_HOST=0.0.0.0:11434"\n' \
  | sudo tee /etc/systemd/system/ollama.service.d/override.conf >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable ollama
sudo systemctl restart ollama

for _ in $(seq 1 30); do
  if ollama list >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

ollama pull gemma3:latest

echo
echo "Setup done."
echo "Log out and back in so docker group apply."
echo "Then: git clone https://github.com/GauravRatnawat/wardrowbe.git /opt/wardrowbe"
