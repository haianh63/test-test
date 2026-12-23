# Hướng dẫn deploy Stock Web + TravelPilot trên 1 VPS

## Tổng quan kiến trúc

```
VPS (Ubuntu 24.04, t3.small hoặc tương đương)
│
├── Caddy (port 80/443) ← reverse proxy + tự cấp HTTPS
│    ├── stock.yourdomain.com  → stock_frontend:80
│    └── travel.yourdomain.com → TravelPilot backend (port 8088)
│
├── Stock Web (docker compose)
│    ├── stock_frontend  (nginx, port 3000 nội bộ)
│    ├── stock_backend   (Flask + gunicorn, port 5000 nội bộ)
│    └── stock_redis     (Redis, port 6379 nội bộ)
│
└── TravelPilot (docker compose)
     ├── caddy  (port 80/443)
     ├── be     (Spring Boot, port 8088 nội bộ)
     └── db     (Postgres + pgvector)
```

> **Lưu ý về port:**  TravelPilot đã có Caddy riêng bên trong compose.prod.yml chiếm port 80/443.
> Vì vậy ta để TravelPilot giữ 80/443, còn Stock Web expose ra port 3000 rồi dùng Caddy hệ thống
> (hoặc config thủ công nginx) forward domain riêng vào đó.
> Chọn 1 trong 2 cách ở Bước 5 bên dưới.

---

## Bước 1 — Tạo VPS

Dùng AWS EC2 Free Plan (xem chi tiết trong TravelPilot-viec-can-lam.pdf, mục 3):

1. Đăng ký AWS → chọn **Free Plan**.
2. Vào **Billing → Budgets → Zero spend budget** để nhận cảnh báo khi có phí phát sinh.
3. Launch instance:
   - Image: **Ubuntu Server 24.04 LTS (x86_64)**
   - Type: **t3.small** (2 vCPU, 2 GB RAM)
   - Key pair: tạo mới, tải file `.pem` về
   - Security group: mở **SSH** (My IP only), **HTTP (80)**, **HTTPS (443)**, **port 3000** (tạm thời để test Stock Web)
   - Ổ đĩa: **20 GB gp3**
4. Vào **Elastic IPs → Allocate → Associate** với instance vừa tạo.

---

## Bước 2 — Kết nối và chuẩn bị VPS

```bash
ssh -i travelpilot.pem ubuntu@<ELASTIC_IP>
```

### Cài Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
newgrp docker
```

### Thêm swap (quan trọng vì RAM chỉ 2 GB)

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

---

## Bước 3 — Deploy TravelPilot

Làm theo đúng hướng dẫn trong file `TravelPilot-viec-can-lam.pdf` (mục 3, trang 6-7).
Tóm tắt nhanh:

```bash
git clone https://github.com/<owner>/travelpilot-app.git
cd travelpilot-app
cp .env.example .env
nano .env
# Điền: AI_PROVIDER, GEMINI_API_KEY hoặc OPENAI_API_KEY,
#        GUEST_TOKEN_SECRET (openssl rand -hex 32),
#        DB_PASSWORD (openssl rand -hex 16),
#        SITE_ADDRESS=https://travel.yourdomain.com

docker compose -f compose.prod.yml up -d --build
# Đợi log: "Seeded 101 catalog places" và "Ingested 401 knowledge chunks"
docker compose -f compose.prod.yml logs -f be
```

Sau bước này TravelPilot chạy ở `https://travel.yourdomain.com` (Caddy bên trong tự cấp HTTPS).

---

## Bước 4 — Deploy Stock Web

### 4.1 Clone code lên VPS

```bash
cd ~
git clone https://github.com/<your-account>/stock-price-web.git
cd stock-price-web
```

### 4.2 Tạo file .env cho backend

```bash
cp backend/.env.example backend/.env
nano backend/.env
```

Điền các giá trị:

```env
CONSUMER_ID=<SSI consumer id>
CONSUMER_SECRET=<SSI consumer secret>
REDIS_HOST=redis
REDIS_PORT=6379
HF_API_KEY=<HuggingFace API key>
VECTORDB_PATH=/app/chatbot/stocks_vectordb
```

### 4.3 Chỉnh VITE_BASE_URL trong docker-compose.yml

Mở `docker-compose.yml`, tìm phần `frontend → build → args` và sửa thành domain thật của bạn:

```yaml
args:
  VITE_BASE_URL: https://stock.yourdomain.com/api
  VITE_WS_BASE_URL: https://stock.yourdomain.com
```

> Nếu chưa có domain, để tạm `http://<ELASTIC_IP>:3000/api` và `http://<ELASTIC_IP>:3000`
> rồi rebuild sau khi có domain.

### 4.4 Build và chạy

```bash
docker compose up -d --build
```

Kiểm tra:

```bash
docker compose ps          # 3 container phải ở trạng thái Up
docker compose logs -f backend   # xem log backend
```

Frontend tạm thời accessible tại `http://<ELASTIC_IP>:3000`.

---

## Bước 5 — Trỏ domain cho Stock Web (chọn 1 trong 2 cách)

### Cách A — Dùng Caddy hệ thống làm reverse proxy (khuyến nghị)

TravelPilot's Caddy đang giữ port 80/443. Ta thêm một Caddy hệ thống bên ngoài
hoặc thay thế bằng Caddy chung.

**Cách đơn giản hơn:** Tắt Caddy bên trong TravelPilot (sửa `compose.prod.yml` expose Caddy ra
port khác, ví dụ 8080), rồi cài Caddy hệ thống xử lý cả 2 domain.

Cài Caddy:

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install caddy
```

Tạo `/etc/caddy/Caddyfile`:

```
stock.yourdomain.com {
    reverse_proxy localhost:3000
}

travel.yourdomain.com {
    reverse_proxy localhost:8088
}
```

```bash
sudo systemctl reload caddy
```

### Cách B — Dùng DuckDNS + sslip.io (không có domain riêng)

- TravelPilot: dùng `tenban.duckdns.org` như hướng dẫn trong PDF.
- Stock Web: truy cập qua `http://<ELASTIC_IP>:3000` (HTTP, không HTTPS).

Cách B đơn giản hơn nhưng Stock Web sẽ không có HTTPS.

---

## Bước 6 — Kiểm tra sau deploy

| Mục | Lệnh / URL |
|-----|-----------|
| Stock Web frontend | `https://stock.yourdomain.com` |
| Stock Web backend health | `https://stock.yourdomain.com/api/vnindex/...` |
| WebSocket | Mở app, kiểm tra tab Network → WS có kết nối |
| TravelPilot | `https://travel.yourdomain.com` |
| TravelPilot health | `https://travel.yourdomain.com/actuator/health` → `{"status":"UP"}` |
| Container logs | `cd ~/stock-price-web && docker compose logs -f` |

---

## Vận hành hàng ngày

### Stock Web

```bash
cd ~/stock-price-web

# Xem log
docker compose logs -f

# Restart
docker compose restart

# Update code mới
git pull
docker compose up -d --build

# Dừng (giữ dữ liệu Redis)
docker compose down
```

### TravelPilot

```bash
cd ~/travelpilot-app

# Update
git pull && docker compose -f compose.prod.yml up -d --build

# Backup Postgres
docker compose -f compose.prod.yml exec db pg_dump -U tp travelpilot > backup_$(date +%Y%m%d).sql

# Dừng (giữ dữ liệu)
docker compose -f compose.prod.yml down
```

### Tiết kiệm credit AWS

Stop instance trên AWS console khi không demo. Elastic IP vẫn tính phí khi instance stopped,
nên nếu không dùng lâu thì Release IP luôn.

---

## Troubleshooting thường gặp

### Stock Web backend không start

```bash
docker compose logs backend
```

Lỗi hay gặp:
- **Redis connection refused** → kiểm tra `REDIS_HOST=redis` trong `.env` (không phải `localhost`)
- **ModuleNotFoundError** → thư viện nào đó cài lỗi, chạy `docker compose build --no-cache backend`
- **tensorflow out of memory** → swap chưa bật, làm lại Bước 2 phần swap

### Stock Web frontend không gọi được API

Kiểm tra `VITE_BASE_URL` và `VITE_WS_BASE_URL` trong `docker-compose.yml`. Hai biến này
được bake vào lúc build, nên sau khi sửa phải rebuild: `docker compose up -d --build frontend`.

### TravelPilot lỗi 28P01 (password auth failed)

```bash
cd ~/travelpilot-app
docker compose -f compose.prod.yml down -v   # XÓA data dev
docker compose -f compose.prod.yml up -d
```

### Port 80/443 bị conflict giữa 2 project

TravelPilot Caddy và Caddy hệ thống không thể cùng bind port 80/443. Chọn **một** trong hai:
1. Dùng Caddy hệ thống (Cách A ở Bước 5) và sửa TravelPilot compose không expose 80/443 ra host.
2. Để TravelPilot giữ 80/443, Stock Web chạy port 3000 mà không có HTTPS.
