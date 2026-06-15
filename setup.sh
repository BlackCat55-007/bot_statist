#!/bin/bash
set -e

apt install -y python3-venv python3-pip

python3 -m venv venv
venv/bin/pip install -r requirements.txt

if [ ! -f .env ]; then
    cp .env.example .env
    echo ""
    echo "Создан файл .env — вставь туда свой BOT_TOKEN:"
    echo "  nano .env"
    echo ""
else
    echo ".env уже существует"
fi

cat > /etc/systemd/system/chatbot.service << EOF
[Unit]
Description=Telegram Chat Stats Bot
After=network.target

[Service]
WorkingDirectory=$(pwd)
ExecStart=$(pwd)/venv/bin/python3 $(pwd)/bot.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl enable chatbot
echo ""
echo "Готово! После заполнения .env запусти:"
echo "  systemctl start chatbot"
echo "  systemctl status chatbot"
