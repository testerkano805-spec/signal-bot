#!/usr/bin/env bash
# Ubuntu/Debian: ставит Docker и запускает бота. Запускать из папки signal_bot, где лежит .env
set -e
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
[ -f .env ] || { echo "Нет файла .env. Сделай: cp .env.example .env && nano .env"; exit 1; }
mkdir -p data
sudo docker compose up -d --build
echo "Готово. Логи: sudo docker compose logs -f"
