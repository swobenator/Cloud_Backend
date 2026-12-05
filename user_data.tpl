#!/bin/bash
set -Eeuo pipefail

export DEBIAN_FRONTEND=noninteractive

#Install required packages
apt-get update -y
apt-get install -y python3.14-venv git curl ca-certificates

#download the AWS RDS CA certificate bundle
curl -fsSL \
  https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem \
  -o /etc/ssl/certs/global-bundle.pem

chmod 644 /etc/ssl/certs/global-bundle.pem

#Create Python virtual environment
python3.14 -m venv /root/venv

#Clone the backend repository
cd /root
git clone https://github.com/swobenator/Cloud_Backend.git
cd /root/Cloud_Backend

#Install Python dependencies
/root/venv/bin/pip install --upgrade pip
/root/venv/bin/pip install -r requirements.txt

#Configure FastAPI systemd service
cat > /etc/systemd/system/fastapi.service <<'EOF'
[Unit]
Description=FastAPI application
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/root/Cloud_Backend
EnvironmentFile=/etc/fastapi.env
ExecStart=/root/venv/bin/uvicorn main:app --host 0.0.0.0 --port ${app_port}
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

#register the service
systemctl daemon-reload

#only start FastAPI once database credentials are configured
if [ -f /etc/fastapi.env ]; then
    systemctl enable --now fastapi
else
    echo "FastAPI service prepared. Configure /etc/fastapi.env before starting."
fi
