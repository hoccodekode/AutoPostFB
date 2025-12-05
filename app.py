from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import requests
import json
import time
from datetime import datetime
app = Flask(__name__)
# Cho phép CORS cho frontend chạy cục bộ
CORS(app) 

# --- Cấu hình Database (Sử dụng SQLite đơn giản) ---
DATABASE = 'scheduled_posts.db'
N8N_WEBHOOK_URL = 'http://localhost:5678/webhook/57950314-fcdd-459a-84e2-23df951bfdc5' # THAY THẾ BẰNG WEBHOOK N8N THẬT CỦA BẠN

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Create table mới không có token, có thêm overall_sentiment_summary."""
    conn = get_db_connection()
    
    # Xóa bảng cũ và tạo lại bảng mới
    conn.execute('DROP TABLE IF EXISTS posts')
    
    # Tạo bảng mới không có token, có overall_sentiment_summary
    conn.execute('''
        CREATE TABLE posts (
            id INTEGER PRIMARY KEY,
            datetime TEXT NOT NULL,
            basic_content TEXT NOT NULL,
            image_description TEXT,
            state TEXT DEFAULT 'Chưa đăng',
            fb_post_id TEXT,
            post_url TEXT,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            shares INTEGER DEFAULT 0,
            analysis_data TEXT,
            overall_sentiment_summary TEXT,
            last_checked_at TEXT
        );
    ''')
    
    # Bảng lưu token Facebook (nhiều bản ghi để lưu lịch sử nếu cần)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS fb_tokens (
            id INTEGER PRIMARY KEY,
            token TEXT NOT NULL,
            page_id TEXT,
            created_at TEXT NOT NULL
        );
    ''')
    
    conn.commit()
    conn.close()
    print("Đã tạo lại bảng posts mới (không có token, có overall_sentiment_summary)")

# Khởi tạo DB khi chạy ứng dụng
init_db()

def migrate_status():
    """Hàm chạy một lần để chuyển trạng thái 'TRIGGERED_N8N' cũ sang 'Chưa đăng'."""
    conn = get_db_connection()
    try:
        # Thực hiện câu lệnh UPDATE để thay thế trạng thái cũ
        cursor = conn.execute(
            "UPDATE posts SET state = 'Chưa đăng' WHERE state = 'TRIGGERED_N8N'"
        )
        conn.commit()
        print(f"Đã cập nhật {cursor.rowcount} bài đăng từ 'TRIGGERED_N8N' sang 'Chưa đăng'.")
    except Exception as e:
        print(f"Lỗi khi thực hiện di chuyển trạng thái: {e}")
        conn.rollback()
    finally:
        conn.close()


## --- API Endpoints ---
 
@app.route('/api/schedule', methods=['POST'])
def schedule_post():
    """Endpoint nhận yêu cầu lập lịch từ Frontend."""
    
    data = request.json 
    
    # Kiểm tra dữ liệu cần thiết (sử dụng biến 'data' đã định nghĩa ở trên)
    required_fields = ['datetime', 'basic_content']
    if not all(field in data for field in required_fields):
        return jsonify({"error": "Thiếu trường dữ liệu bắt buộc (datetime, basic_content)"}), 400

    # Tiếp tục sử dụng biến 'data'
    datetime_val = data['datetime']
    content = data['basic_content']
    image_description = data.get('image_description', '') 
   
    
    conn = get_db_connection()
    try:
        # 1. LƯU VÀO DATABASE (set state = 'Chưa đăng' ngay từ đầu)
        conn.execute(
            # LƯU image_description và state (không có token nữa)
            "INSERT INTO posts (datetime, basic_content, image_description, state) VALUES (?, ?, ?, ?)", 
            (datetime_val, content, image_description, 'Chưa đăng')
        )
        post_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()
        
        # Trả về thành công (không gọi webhook N8N nữa)
        return jsonify({
            "message": "Bài đăng đã được lập lịch thành công.", 
            "post_id": post_id
        }), 200

    except Exception as e:
        conn.rollback()
        return jsonify({"error": f"Lỗi Server: {str(e)}"}), 500
    finally:
        conn.close()

@app.route('/api/posts', methods=['GET'])
def get_all_posts():
    """Trả danh sách tất cả bài đăng cho dashboard frontend (bao gồm các trường mới)."""
    conn = get_db_connection()
    try:
        # Giữ nguyên SELECT * để lấy tất cả các cột đã có trong DB
        posts = conn.execute("SELECT * FROM posts ORDER BY datetime DESC").fetchall()
        
        # Chuyển đổi từ sqlite3.Row sang dictionary
        posts_list = [dict(row) for row in posts]
        
        return jsonify(posts_list), 200
    finally:
        conn.close()

@app.route('/api/post/<int:post_id>/status', methods=['POST'])
def update_post_status(post_id):
    """Endpoint để N8N gọi lại cập nhật trạng thái sau khi đăng bài."""
    
    # --- 1. Xử lý Body JSON (Fix lỗi N8N gửi JSON dưới dạng string) ---
    data = request.get_json(silent=True)
    
    if data is None and request.data:
        try:
            data = json.loads(request.data)
        except json.JSONDecodeError:
            return jsonify({"error": "Dữ liệu Body không phải là JSON hợp lệ (JSONDecodeError)"}), 400

    if not isinstance(data, dict):
         return jsonify({"error": "Body không phải là đối tượng JSON (Dictionary)"}), 400
    # -------------------------------------------------------------------

    # Đọc dữ liệu từ Body đã được phân tích cú pháp
    fb_post_id = data.get('fb_post_id')
    post_url = data.get('post_url') 
    new_state = data.get('state', 'Đã đăng') 

    if not fb_post_id or not post_url:
        return jsonify({"error": "Thiếu fb_post_id hoặc post_url từ N8N"}), 400

    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE posts SET state = ?, fb_post_id = ?, post_url = ? WHERE id = ?",
            (new_state, fb_post_id, post_url, post_id)
        )
        conn.commit()
        return jsonify({"message": f"Cập nhật trạng thái bài đăng {post_id} thành công"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": f"Lỗi Server khi cập nhật DB: {str(e)}"}), 500
    finally:
        conn.close()

# --- Endpoint Lấy Danh sách Bài đã Đăng ---

@app.route('/api/schedule/published', methods=['GET'])
def get_published_posts():
    """
    ENDPOINT MỚI: Dành cho N8N.
    Lấy danh sách các bài đã đăng (state='Đã đăng') và có fb_post_id.
    Data trả về chỉ chứa id và fb_post_id để n8n dùng lấy metrics.
    """
    conn = get_db_connection()
    
    # Lấy các bài đăng đã có trạng thái 'Đã đăng' và có ID bài viết Facebook
    try:
        posts = conn.execute(
            "SELECT id, fb_post_id FROM posts WHERE state = 'Đã đăng' AND fb_post_id IS NOT NULL"
        ).fetchall()
        
        # Chuyển đổi kết quả từ Row object sang list of dictionaries
        posts_list = []
        for post in posts:
            posts_list.append({
                "id": post['id'],
                "fb_post_id": post['fb_post_id']
            })

        return jsonify(posts_list), 200

    except Exception as e:
        return jsonify({"error": f"Lỗi Server khi truy vấn DB: {str(e)}"}), 500
    finally:
        conn.close()

@app.route('/api/fb-token', methods=['POST'])
def save_fb_token():
    """
    Lưu Page Access Token và Page ID (tùy chọn) vào bảng fb_tokens.
    Dùng cho trang login.html hoặc các client khác.
    """
    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({"error": "Body phải là JSON"}), 400

    token = data.get('token')
    page_id = data.get('page_id')

    if not token:
        return jsonify({"error": "Thiếu token"}), 400

    conn = get_db_connection()
    try:
        conn.execute(
            "INSERT INTO fb_tokens (token, page_id, created_at) VALUES (?, ?, DATETIME('now'))",
            (token, page_id)
        )
        conn.commit()
        return jsonify({"message": "Đã lưu token thành công"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": f"Lỗi Server khi lưu token: {str(e)}"}), 500
    finally:
        conn.close()


@app.route('/api/fb-token/latest', methods=['GET'])
def get_latest_fb_token():
    """
    Trả về token Facebook mới nhất trong bảng fb_tokens.
    Có thể dùng từ n8n hoặc tool khác để lấy token hiện tại.
    """
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id, token, page_id, created_at FROM fb_tokens ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return jsonify({"error": "Chưa có token nào được lưu"}), 404
        return jsonify(dict(row)), 200
    except Exception as e:
        return jsonify({"error": f"Lỗi Server khi đọc token: {str(e)}"}), 500
    finally:
        conn.close()


# --- Endpoint Cập nhật Metrics (Sử dụng trong Luồng n8n) ---

@app.route('/api/schedule/update_metrics', methods=['POST'])
def update_post_metrics():
    """
    ENDPOINT MỚI: Dành cho N8N.
    Cập nhật số liệu likes, comments, shares của bài đăng dựa trên id.
    Body: { "post_id": 1, "likes": 100, "comments": 20, "shares": 5 }
    """
    data = request.get_json(silent=True)
    
    if not data or not isinstance(data, dict):
        return jsonify({"error": "Dữ liệu Body không phải là đối tượng JSON hợp lệ"}), 400

    post_id = data.get('post_id')
    likes = data.get('likes', 0)
    comments = data.get('comments', 0)
    shares = data.get('shares', 0)

    if post_id is None:
        return jsonify({"error": "Thiếu post_id"}), 400

    conn = get_db_connection()
    try:
        # Cập nhật số liệu metrics mới nhất
        conn.execute(
            "UPDATE posts SET likes = ?, comments = ?, shares = ?, last_checked_at = DATETIME('now') WHERE id = ?",
            (likes, comments, shares, post_id)
        )
        conn.commit()
        return jsonify({"message": f"Cập nhật metrics cho bài đăng {post_id} thành công"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": f"Lỗi Server khi cập nhật metrics: {str(e)}"}), 500
    finally:
        conn.close()


@app.route('/api/post/<int:post_id>/analysis', methods=['POST'])
def update_post_analysis(post_id):
    """
    Cập nhật trường analysis_data và overall_sentiment_summary cho bài đăng.
    Body: { 
        "analysis": "chuỗi phân tích",
        "overall_sentiment_summary": "tổng kết sentiment" // tùy chọn
    }
    """
    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return jsonify({"error": "Body phải là JSON"}), 400

    analysis = data.get('analysis')
    overall_sentiment = data.get('overall_sentiment_summary')
    
    if analysis is None:
        return jsonify({"error": "Thiếu trường analysis"}), 400

    conn = get_db_connection()
    try:
        # Cập nhật cả analysis_data và overall_sentiment_summary (nếu có)
        if overall_sentiment is not None:
            conn.execute(
                "UPDATE posts SET analysis_data = ?, overall_sentiment_summary = ? WHERE id = ?",
                (analysis, overall_sentiment, post_id)
            )
        else:
            conn.execute(
                "UPDATE posts SET analysis_data = ? WHERE id = ?",
                (analysis, post_id)
            )
        conn.commit()
        return jsonify({"message": f"Cập nhật phân tích cho bài {post_id} thành công"}), 200
    except Exception as e:
        conn.rollback()
        return jsonify({"error": f"Lỗi Server khi cập nhật phân tích: {str(e)}"}), 500
    finally:
        conn.close()

# Hàm tiện ích để chuyển hàng (row) từ DB thành dictionary
def row_to_dict(row):
    return {col: row[col] for col in row.keys()}

@app.route('/api/schedule/pending', methods=['GET'])
def get_pending_posts():
    """
    Endpoint để N8N Scheduler gọi.
    Tìm tất cả các bài đã đến giờ đăng và có trạng thái 'Chưa đăng'.
    """
    
    conn = get_db_connection()
    # SỬ DỤNG ĐỊNH DẠNG ISO VÀ THÊM GIÂY CHO ĐỘ CHÍNH XÁC CAO HƠN
    current_time_str = datetime.now().strftime('%Y-%m-%dT%H:%M:%S') 
    
    sql_query = """
            SELECT * FROM posts 
            WHERE state = 'Chưa đăng' 
              AND datetime <= ?  
            ORDER BY datetime ASC
            """
    
    # THÊM LOGGING để kiểm tra giá trị thời gian hiện tại VÀ CÂU LỆNH SQL
    print(f"--- Đang kiểm tra lịch trình ---")
    print(f"Thời gian so sánh hiện tại: {current_time_str}")
    print(f"Truy vấn SQL (sẽ được thực thi): {sql_query.strip()} với tham số ('{current_time_str}',)")

    try:
        posts = conn.execute(
            sql_query,
            (current_time_str,)
        ).fetchall()
        
        # THÊM LOGGING để kiểm tra số lượng bài đăng được tìm thấy
        print(f"Tìm thấy {len(posts)} bài đăng đang chờ.")

        # Chuyển đổi kết quả thành JSON
        posts_list = [row_to_dict(post) for post in posts] 
        
        return jsonify(posts_list), 200
        
    except Exception as e:
        print(f"Lỗi DB khi kiểm tra lịch trình: {str(e)}")
        # Gửi lỗi chi tiết ra ngoài để tiện gỡ lỗi N8N
        return jsonify({"error": f"Lỗi Server khi kiểm tra lịch trình: {str(e)}"}), 500
    finally:
        conn.close()
        
if __name__ == '__main__':
    # Chạy hàm di chuyển trạng thái khi ứng dụng khởi động
    migrate_status()
    app.run(debug=True, host='0.0.0.0', port=5000)