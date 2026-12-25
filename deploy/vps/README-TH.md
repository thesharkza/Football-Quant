# ย้าย Football-Quant ไป VPS Linux (2 คอร์ / 4 GB เช่น SSD 1 Linux)

ใช้เวลาประมาณ 30–45 นาที ทำตามทีละขั้น

## สิ่งที่ได้หลังติดตั้ง
- แอปเปิดที่ `https://<ไอพี>.sslip.io` (มี HTTPS ให้อัตโนมัติ) หรือโดเมนของคุณเอง
- แอปรันตลอด 24 ชม. ไม่หลับ รีบูตเครื่องแล้วเปิดเอง
- งานเบื้องหลังทั้งหมดเริ่มเองหลังแอปเปิด (เครื่องเปิดหน้าแอปให้ตัวเอง `fq-warm` ทุก 30 นาที)
- ข้อมูลอยู่บนดิสก์ที่ `/var/lib/football-quant` รีสตาร์ตแล้วไม่ต้องดึงจาก Google Sheets ใหม่ (ยังซิงก์ขึ้นชีตเหมือนเดิม)
- **อัปเดตเอง:** ทุก 5 นาทีเครื่องเช็ก GitHub ถ้ามีการ merge เข้า main จะดึงโค้ดใหม่และรีสตาร์ตแอปเอง (ประมาณ 1 นาที)

## ขั้นที่ 1 · สั่งซื้อและสร้างเครื่อง
1. เลือกแพ็กเกจ **Linux** 2 คอร์ / แรม 4 GB (เช่น SSD 1)
2. ระบบปฏิบัติการ: **Ubuntu 24.04** (หรือ 22.04) ไม่ใช่ Windows
3. จดไว้: **IP ของเครื่อง** และ **รหัสผ่าน root** (หรือใช้ SSH key ตามที่ผู้ให้บริการมีให้)

## ขั้นที่ 2 · เข้าเครื่องผ่าน SSH
- **Windows 10/11:** เปิด PowerShell · **Mac:** เปิด Terminal
- พิมพ์ (แทน `1.2.3.4` ด้วย IP จริง) แล้วใส่รหัสผ่าน root:

```bash
ssh root@1.2.3.4
```

ครั้งแรกจะถาม `Are you sure you want to continue connecting` ให้พิมพ์ `yes`

## ขั้นที่ 3 · รันสคริปต์ติดตั้ง (คำสั่งเดียว ใช้เวลา 5–10 นาที)

```bash
curl -fsSL https://raw.githubusercontent.com/thesharkza/Football-Quant/main/deploy/vps/install.sh | sudo bash
```

ถ้ามีโดเมนของตัวเองแล้ว (ชี้ A record มาที่ IP เครื่องก่อน) ใช้แบบนี้แทน:

```bash
curl -fsSL https://raw.githubusercontent.com/thesharkza/Football-Quant/main/deploy/vps/install.sh | sudo DOMAIN=fq.example.com bash
```

จบแล้วจะแสดง **ลิงก์แอป** และ **redirect_uri** ให้จดไว้

## ขั้นที่ 4 · ใส่ Secrets
1. เปิด Streamlit Cloud → แอปของคุณ → **Settings → Secrets** → คัดลอกข้อความทั้งหมด
2. บน VPS พิมพ์:

```bash
sudo nano /home/fq/.streamlit/secrets.toml
```

3. ลบข้อความเดิมในไฟล์ แล้ววางข้อความที่คัดลอกมา (คลิกขวาเพื่อวางใน PowerShell)
4. ในหัวข้อ `[auth]` แก้ `redirect_uri` เป็นค่าที่สคริปต์แสดง เช่น `https://1-2-3-4.sslip.io/oauth2callback`
5. บันทึก: กด `Ctrl+O` → `Enter` → ออก `Ctrl+X`

## ขั้นที่ 5 · เพิ่ม redirect URI ใน Google (สำหรับปุ่มล็อกอินด้วย Google)
1. เปิด Google Cloud Console → **APIs & Services → Credentials** → OAuth client ที่ใช้กับแอปนี้
2. **Authorized redirect URIs** → Add URI → ใส่ค่าเดียวกับขั้นที่ 4 → Save (อาจรอ 5 นาทีให้มีผล)

> ถ้า Google ไม่ยอมรับโดเมน `sslip.io` ให้ซื้อโดเมนถูก ๆ (ปีละไม่กี่ร้อยบาท) แล้วรันขั้นที่ 3 ใหม่แบบใส่ `DOMAIN=` หรือชั่วคราวใช้ `APP_PASSWORD` แทน `[auth]`

## ขั้นที่ 6 · ปิดแอปบน Streamlit Cloud ก่อน แล้วค่อยเปิดบน VPS
**สำคัญ:** ห้ามรันสองที่พร้อมกัน ไม่งั้นทั้งสองเครื่องจะดึง API ซ้ำและเขียนทับกันใน Google Sheets

1. Streamlit Cloud → แอปของคุณ → **Settings → Delete app** (โค้ดบน GitHub และข้อมูลในชีตไม่หาย)
2. รอประมาณ 5 นาที แล้วบน VPS พิมพ์:

```bash
sudo systemctl restart football-quant
```

3. เปิดลิงก์แอป ครั้งแรกจะดึงข้อมูลจาก Google Sheets (1–3 นาที) จากนั้นจะเร็ว

## ขั้นที่ 7 · GitHub keepalive
เปลี่ยน GitHub Secret `APP_URL` เป็นลิงก์ใหม่ (repo → Settings → Secrets and variables → Actions) เพื่อให้มันคอยเช็กว่าแอปยังเปิดอยู่ ถ้าเปิดไม่ได้ GitHub จะส่งอีเมลแจ้ง หรือจะปิด workflow นี้ก็ได้ (Actions → keepalive → Disable workflow)

## คำสั่งที่ใช้บ่อย

ดู log แอปแบบสด (ออกด้วย `Ctrl+C`):

```bash
sudo journalctl -u football-quant -f
```

สถานะแอป:

```bash
sudo systemctl status football-quant
```

รีสตาร์ตแอป:

```bash
sudo systemctl restart football-quant
```

ตรวจความเร็ว / ใครกิน CPU (~40 วินาที):

```bash
sudo bash /opt/football-quant/deploy/vps/check.sh
```

อัปเดตโค้ดทันทีโดยไม่รอ 5 นาที:

```bash
sudo bash /opt/football-quant/deploy/vps/update.sh
```

ดูการใช้ CPU/แรม:

```bash
top
```

## สำรองข้อมูล
ข้อมูลซิงก์ขึ้น Google Sheets อยู่แล้ว ถ้าอยากสำรองไฟล์บนเครื่องด้วย ให้เปิด snapshot/backup ในหน้าผู้ให้บริการ VPS

## ถ้ามีปัญหา
- เปิดลิงก์ไม่ได้: ดู `sudo systemctl status caddy football-quant` และเช็กว่าผู้ให้บริการไม่ได้ปิดพอร์ต 80/443
- ล็อกอิน Google ไม่ได้ (`redirect_uri_mismatch`): ค่าในขั้นที่ 4 กับ 5 ต้องตรงกันทุกตัวอักษร
- ส่งผลของ `sudo journalctl -u football-quant -n 100` มาให้ผมดูได้ (ตรวจก่อนว่าไม่มี key อยู่ในข้อความ)
