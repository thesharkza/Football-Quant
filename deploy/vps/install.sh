#!/usr/bin/env bash
# ติดตั้ง Football-Quant บน VPS Ubuntu 22.04/24.04 (2 คอร์ / 4 GB ขึ้นไป) · รันด้วย root:
#   curl -fsSL https://raw.githubusercontent.com/thesharkza/Football-Quant/main/deploy/vps/install.sh | sudo bash
# ตั้งโดเมนเองได้: ... | sudo DOMAIN=fq.example.com bash   (ไม่ตั้ง = ใช้ <ip>.sslip.io)
# รันซ้ำได้ทุกเมื่อ (ไม่ลบข้อมูล/Secrets ที่มีอยู่)
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/thesharkza/Football-Quant.git}"
BRANCH="${BRANCH:-main}"
APP_USER="fq"
APP_DIR="/opt/football-quant"
VENV="/opt/fq-venv"
DATA_DIR="/var/lib/football-quant"
SECRETS="/home/${APP_USER}/.streamlit/secrets.toml"
PORT=8501

say() { printf '\n\033[1;36m==> %s\033[0m\n' "$*"; }
[ "$(id -u)" = 0 ] || { echo "ต้องรันด้วย root (ใส่ sudo)"; exit 1; }
export DEBIAN_FRONTEND=noninteractive

say "ติดตั้งแพ็กเกจระบบ"
apt-get update -q
apt-get install -y -q python3 python3-venv python3-pip git curl ufw ca-certificates gnupg debian-keyring debian-archive-keyring apt-transport-https
if ! command -v caddy >/dev/null 2>&1; then
  if ! apt-get install -y -q caddy 2>/dev/null; then
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -q && apt-get install -y -q caddy
  fi
fi

say "swap 2 GB (กันแรมเต็มตอนโหลดข้อมูลก้อนใหญ่)"
if [ -z "$(swapon --show --noheadings)" ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
timedatectl set-timezone Asia/Bangkok || true

say "ผู้ใช้ ${APP_USER} และโฟลเดอร์"
id "$APP_USER" >/dev/null 2>&1 || useradd -m -s /bin/bash "$APP_USER"
mkdir -p "$DATA_DIR/warm" "/home/${APP_USER}/.streamlit"
chown -R "$APP_USER:$APP_USER" "$DATA_DIR" "/home/${APP_USER}/.streamlit"

say "ดึงโค้ดจาก GitHub (${BRANCH})"
if [ -d "$APP_DIR/.git" ]; then
  git -C "$APP_DIR" fetch -q origin "$BRANCH" && git -C "$APP_DIR" reset -q --hard "origin/$BRANCH"
else
  git clone -q -b "$BRANCH" "$REPO_URL" "$APP_DIR"
fi
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
git config --system --add safe.directory "$APP_DIR" 2>/dev/null || true

say "Python venv + ไลบรารี (ครั้งแรกใช้ 2-5 นาที)"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$APP_DIR/requirements.txt" playwright
# เบราว์เซอร์สำหรับ fq-warm (เปิดหน้าแอปจากในเครื่อง) · เก็บที่ /opt/ms-playwright ให้ผู้ใช้ fq อ่านได้
PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright "$VENV/bin/python" -m playwright install --with-deps chromium >/dev/null
chmod -R a+rX /opt/ms-playwright
chown -R "$APP_USER:$APP_USER" "$VENV"

say "ไฟล์ Secrets"
if [ ! -s "$SECRETS" ]; then
  cat > "$SECRETS" <<'TOML'
# วางข้อความทั้งหมดจาก Streamlit Cloud → Settings → Secrets ทับไฟล์นี้
# แล้วแก้ [auth] redirect_uri เป็น https://<โดเมนของ VPS>/oauth2callback
TOML
fi
chown "$APP_USER:$APP_USER" "$SECRETS" && chmod 600 "$SECRETS"

say "บริการ systemd"
cat > /etc/systemd/system/football-quant.service <<UNIT
[Unit]
Description=Football-Quant (Streamlit)
After=network-online.target
Wants=network-online.target

[Service]
User=${APP_USER}
WorkingDirectory=${APP_DIR}
Environment=QUANT_DATA_DIR=${DATA_DIR}
Environment=PYTHONUNBUFFERED=1
ExecStart=${VENV}/bin/streamlit run app.py --server.address 127.0.0.1 --server.port ${PORT} --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false
ExecStartPost=+/bin/systemctl start --no-block fq-warm.service
Restart=always
RestartSec=5
TimeoutStopSec=30

[Install]
WantedBy=multi-user.target
UNIT

# เปิดหน้าแอปจากในเครื่อง 1 ครั้ง → app._boot_bg เริ่มงานเบื้องหลังทั้งหมด (หลังรีสตาร์ต/ทุก 30 นาทีเผื่อเธรดหลุด)
cat > /etc/systemd/system/fq-warm.service <<UNIT
[Unit]
Description=Football-Quant warm-up (start background threads)
After=football-quant.service

[Service]
Type=oneshot
User=${APP_USER}
WorkingDirectory=${DATA_DIR}/warm
Environment=APP_URL=http://127.0.0.1:${PORT}
Environment=PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
ExecStartPre=/bin/sleep 10
ExecStart=${VENV}/bin/python ${APP_DIR}/tools/keepalive.py
TimeoutStartSec=600
UNIT

cat > /etc/systemd/system/fq-warm.timer <<UNIT
[Unit]
Description=Football-Quant warm-up every 30 min

[Timer]
OnBootSec=3min
OnUnitActiveSec=30min

[Install]
WantedBy=timers.target
UNIT

# อัปเดตโค้ดอัตโนมัติเมื่อ main มี commit ใหม่ (หลัง merge)
cat > /etc/systemd/system/fq-update.service <<UNIT
[Unit]
Description=Football-Quant auto update from GitHub

[Service]
Type=oneshot
ExecStart=/bin/bash ${APP_DIR}/deploy/vps/update.sh
UNIT

cat > /etc/systemd/system/fq-update.timer <<UNIT
[Unit]
Description=Football-Quant auto update every 5 min

[Timer]
OnBootSec=5min
OnUnitActiveSec=5min

[Install]
WantedBy=timers.target
UNIT

say "โดเมน + HTTPS (Caddy)"
if [ -z "${DOMAIN:-}" ]; then
  if [ -f /etc/caddy/fq-domain ]; then DOMAIN="$(cat /etc/caddy/fq-domain)"; else
    IP="$(curl -fsS4 --max-time 10 https://api.ipify.org || hostname -I | awk '{print $1}')"
    DOMAIN="$(echo "$IP" | tr . -).sslip.io"
  fi
fi
echo "$DOMAIN" > /etc/caddy/fq-domain
cat > /etc/caddy/Caddyfile <<CADDY
${DOMAIN} {
	encode gzip
	reverse_proxy 127.0.0.1:${PORT}
}
CADDY
systemctl enable -q caddy && systemctl restart caddy

say "ไฟร์วอลล์ (เปิดแค่ SSH / 80 / 443)"
ufw allow OpenSSH >/dev/null && ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

systemctl daemon-reload
systemctl enable -q fq-update.timer fq-warm.timer football-quant.service
systemctl start fq-update.timer fq-warm.timer
if grep -q '^SHEETS_URL' "$SECRETS"; then
  systemctl restart football-quant.service
  STATE="แอปเริ่มทำงานแล้ว"
else
  STATE="ยังไม่เริ่มแอป: วาง Secrets ก่อน แล้วรัน  sudo systemctl restart football-quant"
fi

cat <<DONE

==================================================================
 ติดตั้งเสร็จ · ${STATE}
 ลิงก์แอป:      https://${DOMAIN}
 แก้ Secrets:   sudo nano ${SECRETS}
 redirect_uri:  https://${DOMAIN}/oauth2callback
 ดู log:        sudo journalctl -u football-quant -f
 ข้อมูลแอป:     ${DATA_DIR}
==================================================================
DONE
