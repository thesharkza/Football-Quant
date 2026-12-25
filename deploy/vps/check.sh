#!/usr/bin/env bash
# ตรวจความเร็วแอปบน VPS: sudo bash /opt/football-quant/deploy/vps/check.sh  (ใช้เวลา ~40 วินาที, ไม่แสดง key)
APP=/opt/football-quant
P=$(systemctl show -p MainPID --value football-quant)
echo "== เครื่อง"; echo "CPU $(nproc) คอร์ · $(uptime | sed 's/.*load/load/')"; free -h | sed -n 2,3p; df -h / | tail -1
echo "== ข้อมูล"; du -sh /var/lib/football-quant | cut -f1; ls -lhS /var/lib/football-quant | awk 'NR>1&&NR<8{print $5, $9}'
echo "== แอป"; ps -o etime=,%cpu=,rss=,nlwp= -p "$P" | awk '{printf "รันมา %s · CPU เฉลี่ย %s%% · RAM %.0f MB · %s เธรด\n",$1,$2,$3/1024,$4}'
echo "== เวลาตอบหน้าเว็บ (ในเครื่อง)"; for _ in 1 2 3; do curl -s -o /dev/null -w "%{time_total}s " http://127.0.0.1:8501/_stcore/health; done; echo
[ -x /opt/fq-venv/bin/py-spy ] || /opt/fq-venv/bin/pip install -q py-spy
echo "== ใครกิน CPU (เก็บ 30 วินาที)"
/opt/fq-venv/bin/py-spy record -p "$P" -d 30 -r 20 --threads --full-filenames --nonblocking --format raw -o /tmp/fqprof.txt >/dev/null 2>&1
awk -v app="$APP/" '{n=$NF; tot+=n; t=$0; sub(/;.*/,"",t); sub(/^thread \([0-9]+\): /,"",t); sub(/-?v?[0-9]+$/,"",t); th[t]+=n
  m=split($0,f,";"); leaf=""; for(i=m;i>1;i--) if(index(f[i],app)){leaf=f[i]; break}
  if(leaf!=""){sub(/ [0-9]+$/,"",leaf); gsub(app,"",leaf); fn[leaf]+=n}}
  END{print "เวลาที่ใช้ CPU ใน 30 วิ ≈ " sprintf("%.1f",tot/20) " วินาที"
  for(k in th) printf "  %5.1f s  %s\n", th[k]/20, k | "sort -rn | head -8"; close("sort -rn | head -8")
  print "-- จุดในโค้ดที่หนักสุด"; for(k in fn) printf "  %5.1f s  %s\n", fn[k]/20, k | "sort -rn | head -10"}' /tmp/fqprof.txt
echo "== error ชั่วโมงล่าสุด"; journalctl -u football-quant --since "-1h" --no-pager | grep -ciE "traceback|error"
