#!/usr/bin/env bash
# fq-update.timer เรียกทุก 5 นาที: ถ้า main มี commit ใหม่ → ดึงโค้ด (+ ไลบรารีถ้า requirements เปลี่ยน) แล้วรีสตาร์ตแอป
# รันเองได้: sudo bash /opt/football-quant/deploy/vps/update.sh
set -euo pipefail
APP_DIR="/opt/football-quant"; VENV="/opt/fq-venv"; BRANCH="${BRANCH:-main}"
cd "$APP_DIR"
git fetch -q origin "$BRANCH"
OLD="$(git rev-parse HEAD)"; NEW="$(git rev-parse "origin/$BRANCH")"
[ "$OLD" = "$NEW" ] && exit 0
REQ_CHANGED=0
git diff --quiet "$OLD" "$NEW" -- requirements.txt || REQ_CHANGED=1
git reset -q --hard "$NEW"
chown -R fq:fq "$APP_DIR"
[ "$REQ_CHANGED" = 1 ] && "$VENV/bin/pip" install -q -r requirements.txt
systemctl restart football-quant.service
echo "อัปเดต ${OLD:0:7} → ${NEW:0:7}"
