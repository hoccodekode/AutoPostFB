## 📝 README.md - Hệ thống Đăng bài Tự động Facebook

### 1. Tổng quan Dự án

Hệ thống tích hợp **Flask Backend** (Python), **SQLite Database**, **N8N Workflow** (xử lý đăng bài và AI tạo ảnh), và **Frontend Web** (HTML/JS) để tự động hóa việc lập lịch và đăng bài lên Facebook Page.

---

### 2. ✅ Trạng thái Hiện tại (Đã Hoàn thành)

#### 2.1. Database (SQLite)
- ✅ **Bảng `posts`**: Lưu trữ bài đăng với đầy đủ các trường:
  - `id`, `datetime`, `basic_content`, `image_description`
  - `state` (Chưa đăng, Đã đăng, v.v.)
  - `fb_post_id`, `post_url`
  - `likes`, `comments`, `shares` (metrics)
  - `token`, `analysis_data`, `last_checked_at`
- ✅ **Bảng `fb_tokens`**: Lưu trữ Facebook Page Access Token và Page ID

#### 2.2. Backend API (Flask)
- ✅ `POST /api/schedule` - Lập lịch bài đăng mới (lưu vào DB, không gọi webhook)
- ✅ `GET /api/posts` - Lấy danh sách tất cả bài đăng (cho dashboard)
- ✅ `POST /api/post/<post_id>/status` - N8N cập nhật trạng thái sau khi đăng bài
- ✅ `GET /api/schedule/pending` - N8N lấy danh sách bài chờ đăng (đã đến giờ)
- ✅ `GET /api/schedule/published` - N8N lấy danh sách bài đã đăng (để lấy metrics)
- ✅ `POST /api/schedule/update_metrics` - N8N cập nhật likes/comments/shares
- ✅ `POST /api/fb-token` - Lưu Facebook Page Access Token vào DB
- ✅ `GET /api/fb-token/latest` - Lấy token Facebook mới nhất

#### 2.3. Frontend
- ✅ **`index.html`**: Dashboard với:
  - Form lập lịch bài đăng (datetime, content, image_description)
  - Bảng hiển thị tất cả bài đăng với trạng thái, metrics, link
  - Tự động lấy token từ localStorage (nếu đã đăng nhập)
- ✅ **`login.html`**: Trang đăng nhập/nhập Facebook Page Token
  - Lưu token vào localStorage và gửi lên backend lưu vào DB

#### 2.4. Tích hợp N8N
- ✅ N8N Scheduler gọi `GET /api/schedule/pending` định kỳ để lấy bài chờ đăng
- ✅ N8N đăng bài lên Facebook và gọi `POST /api/post/<id>/status` để cập nhật
- ✅ N8N Polling gọi `GET /api/schedule/published` để lấy bài đã đăng
- ✅ N8N lấy metrics từ Facebook API và gọi `POST /api/schedule/update_metrics`

---

### 3. 🗂️ Cấu trúc File

```
windshop3/
├── app.py                 # Flask Backend (API endpoints)
├── index.html            # Dashboard Frontend (lập lịch + xem bài đăng)
├── login.html            # Trang đăng nhập/nhập Facebook Token
├── scheduled_posts.db    # SQLite Database
├── read.me               # Tài liệu này
└── venv/                 # Python Virtual Environment
```

---

### 4. 🚀 Hướng dẫn Sử dụng

#### 4.1. Khởi động Backend
```bash
cd /home/ndphong/web/windshop3
source venv/bin/activate  # hoặc ./venv/bin/python app.py
python app.py
```
Backend chạy tại: `http://0.0.0.0:5000` (có thể truy cập từ N8N container)

#### 4.2. Sử dụng Frontend
1. Mở `login.html` trong browser → Nhập Facebook Page Access Token → Lưu
2. Mở `index.html` → Lập lịch bài đăng → Xem dashboard

#### 4.3. Cấu hình N8N Workflow
- **Scheduler Node**: Gọi `GET http://172.17.0.1:5000/api/schedule/pending` định kỳ (ví dụ: mỗi phút)
- **HTTP Request Node**: Đăng bài lên Facebook → Gọi `POST http://172.17.0.1:5000/api/post/{post_id}/status`
- **Polling Node**: Gọi `GET http://172.17.0.1:5000/api/schedule/published` → Lấy metrics → Gọi `POST http://172.17.0.1:5000/api/schedule/update_metrics`

---

### 5. 📊 Luồng Hoạt động

```
1. User → Frontend (index.html)
   ↓ Nhập thông tin bài đăng
2. Frontend → POST /api/schedule
   ↓ Lưu vào DB với state = 'Chưa đăng'
3. N8N Scheduler → GET /api/schedule/pending
   ↓ Lấy bài đã đến giờ đăng
4. N8N → Đăng bài lên Facebook
   ↓ POST /api/post/{id}/status (cập nhật fb_post_id, post_url, state='Đã đăng')
5. N8N Polling → GET /api/schedule/published
   ↓ Lấy bài đã đăng
6. N8N → Lấy metrics từ Facebook API
   ↓ POST /api/schedule/update_metrics (cập nhật likes, comments, shares)
7. Frontend → GET /api/posts
   ↓ Hiển thị dashboard với metrics mới nhất
```

---

### 6. 🔧 Các Trạng thái Bài đăng

- **`Chưa đăng`**: Bài đã lập lịch, chờ đến giờ đăng
- **`Đã đăng`**: Bài đã được đăng lên Facebook (có `fb_post_id` và `post_url`)

---

### 7. 📝 API Endpoints Chi tiết

#### 7.1. Lập lịch Bài đăng
```http
POST /api/schedule
Content-Type: application/json

{
  "datetime": "2025-12-05T10:00",
  "basic_content": "Nội dung bài đăng",
  "image_description": "Mô tả ảnh cho AI",
  "token": "EAABsb..." // tùy chọn
}
```

#### 7.2. Lấy Danh sách Bài đăng
```http
GET /api/posts
→ Trả về: [{ id, datetime, basic_content, state, likes, comments, shares, ... }]
```

#### 7.3. N8N Cập nhật Trạng thái
```http
POST /api/post/{post_id}/status
Content-Type: application/json

{
  "fb_post_id": "123456789_987654321",
  "post_url": "https://www.facebook.com/...",
  "state": "Đã đăng"
}
```

#### 7.4. N8N Lấy Bài chờ Đăng
```http
GET /api/schedule/pending
→ Trả về: [{ id, datetime, basic_content, image_description, ... }]
```

#### 7.5. N8N Cập nhật Metrics
```http
POST /api/schedule/update_metrics
Content-Type: application/json

{
  "post_id": 1,
  "likes": 100,
  "comments": 20,
  "shares": 5
}
```

#### 7.6. Lưu Facebook Token
```http
POST /api/fb-token
Content-Type: application/json

{
  "token": "EAABsb...",
  "page_id": "123456789012345" // tùy chọn
}
```

#### 7.7. Lấy Token Mới nhất
```http
GET /api/fb-token/latest
→ Trả về: { id, token, page_id, created_at }
```

---

### 8. 🗄️ Database Schema

#### Bảng `posts`
```sql
CREATE TABLE posts (
    id INTEGER PRIMARY KEY,
    datetime TEXT NOT NULL,
    basic_content TEXT NOT NULL,
    image_description TEXT,
    state TEXT DEFAULT 'Chưa lên lịch',
    fb_post_id TEXT,
    post_url TEXT,
    token TEXT,
    likes INTEGER DEFAULT 0,
    comments INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    analysis_data TEXT,
    last_checked_at TEXT
);
```

#### Bảng `fb_tokens`
```sql
CREATE TABLE fb_tokens (
    id INTEGER PRIMARY KEY,
    token TEXT NOT NULL,
    page_id TEXT,
    created_at TEXT NOT NULL
);
```

---

### 9. ⚠️ Lưu Ý

- Backend chạy trên `host='0.0.0.0'` để N8N container có thể truy cập được
- N8N cần dùng IP `172.17.0.1:5000` (hoặc IP host) thay vì `127.0.0.1:5000`
- Token Facebook được lưu cả trong localStorage (frontend) và DB (backend)
- Định dạng `datetime` phải là ISO format: `YYYY-MM-DDTHH:MM` hoặc `YYYY-MM-DDTHH:MM:SS`

---

### 10. 🔄 Cập nhật Gần Đây

- ✅ Đã xóa webhook N8N khỏi `/api/schedule` (N8N tự polling)
- ✅ Đã thêm bảng `fb_tokens` để lưu token
- ✅ Đã thêm endpoint lấy token mới nhất
- ✅ Đã cải thiện xử lý lỗi và logging
- ✅ Frontend tự động lấy token từ localStorage khi lập lịch

---

### 11. 📞 Hỗ trợ

Nếu gặp lỗi, kiểm tra:
1. Flask backend có đang chạy không (`python app.py`)
2. Database có tồn tại và có đúng schema không
3. N8N có thể kết nối được backend không (kiểm tra IP/port)
4. Token Facebook có hợp lệ và có quyền đăng bài không


Các bước cần làm lần sau:
Mở n8n: Đảm bảo n8n của bạn đang chạy và có thể truy cập được tại http://localhost:5678.

Chạy lại ngrok: Mở Terminal/Command Prompt và chạy:

Bash

ngrok http 5678
Lấy URL mới: Bạn cần lấy URL mới hiển thị ở dòng Forwarding (ví dụ: https://xyz-random-id.ngrok-free.dev).

Cập nhật Facebook: Đây là bước quan trọng nhất! Bạn bắt buộc phải vào cấu hình Webhook trong ứng dụng Facebook (Meta Developer App) và thay thế Callback URL cũ bằng URL mới này.