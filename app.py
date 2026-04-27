from flask import Flask, request, g, render_template_string, send_from_directory, redirect, url_for, flash, session
import sqlite3
import os
import uuid
from functools import wraps
from werkzeug.utils import secure_filename

app = Flask(__name__)
# Ganti dengan secret key yang lebih kuat di production
app.secret_key = os.environ.get('SECRET_KEY', 'qr-secret-key-2024')
app.config['ADMIN_PASSWORD'] = os.environ.get('ADMIN_PASSWORD', 'admin123')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'uploads')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(os.path.join(BASE_DIR, 'qr_codes.db'))
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db():
    db = get_db()
    db.execute('''
        CREATE TABLE IF NOT EXISTS qr (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            file_path TEXT NOT NULL
        )
    ''')
    db.commit()


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


# Inisialisasi database saat startup
with app.app_context():
    init_db()


def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('is_admin'):
            flash('Anda harus login sebagai admin untuk mengakses halaman tersebut.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        password = request.form.get('password', '')
        if password == app.config['ADMIN_PASSWORD']:
            session['is_admin'] = True
            flash('Login berhasil! Selamat datang, Admin.', 'success')
            return redirect(url_for('index'))
        else:
            flash('Password salah!', 'error')
    return render_template_string(LOGIN_TEMPLATE)


@app.route('/logout')
def logout():
    session.pop('is_admin', None)
    flash('Anda telah logout.', 'success')
    return redirect(url_for('index'))


@app.route('/', methods=['GET'])
def index():
    db = get_db()
    query = request.args.get('q', '').strip()
    is_admin = session.get('is_admin', False)

    qr_list = []
    if query:
        qr_list = db.execute(
            "SELECT * FROM qr WHERE name LIKE ? ORDER BY name",
            ('%' + query + '%',)
        ).fetchall()
    elif is_admin:
        # Admin yang tidak sedang mencari bisa melihat semua QR
        qr_list = db.execute("SELECT * FROM qr ORDER BY name").fetchall()

    return render_template_string(
        HTML_TEMPLATE,
        qr_list=qr_list,
        query=query,
        is_admin=is_admin,
        basename=os.path.basename
    )


@app.route('/add', methods=['POST'])
@admin_required
def add_qr():
    name = request.form.get('name', '').strip()
    file = request.files.get('qr_code')

    if not name:
        flash('Nama tidak boleh kosong!', 'error')
        return redirect(url_for('index'))

    if not file or file.filename == '':
        flash('File tidak boleh kosong!', 'error')
        return redirect(url_for('index'))

    if not allowed_file(file.filename):
        flash('Tipe file tidak valid! (Hanya PNG, JPG, JPEG, GIF)', 'error')
        return redirect(url_for('index'))

    ext = file.filename.rsplit('.', 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex[:8]}_{secure_filename(name)}.{ext}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
    file.save(file_path)

    db = get_db()
    try:
        db.execute('INSERT INTO qr (name, file_path) VALUES (?, ?)', (name, file_path))
        db.commit()
        flash('QR code berhasil ditambahkan!', 'success')
    except sqlite3.IntegrityError:
        flash('Nama sudah ada! Gunakan nama lain.', 'error')
        if os.path.exists(file_path):
            os.remove(file_path)

    return redirect(url_for('index'))


@app.route('/qr/<name>')
def show_qr(name):
    db = get_db()
    qr = db.execute('SELECT * FROM qr WHERE name = ?', (name,)).fetchone()
    if qr:
        return render_template_string(
            QR_DETAIL_TEMPLATE,
            name=qr['name'],
            filename=os.path.basename(qr['file_path']),
            is_admin=session.get('is_admin', False)
        )
    else:
        flash('QR code tidak ditemukan!', 'error')
        return redirect(url_for('index'))


@app.route('/delete/<name>', methods=['POST'])
@admin_required
def delete_qr(name):
    db = get_db()
    qr = db.execute('SELECT * FROM qr WHERE name = ?', (name,)).fetchone()
    if qr:
        file_path = qr['file_path']
        if os.path.exists(file_path):
            os.remove(file_path)
        db.execute('DELETE FROM qr WHERE name = ?', (name,))
        db.commit()
        flash('QR code berhasil dihapus!', 'success')
    else:
        flash('QR code tidak ditemukan!', 'error')
    return redirect(url_for('index'))


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


LOGIN_TEMPLATE = '''
<!doctype html>
<html lang="id">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Login Admin - QR Code Manager</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f0f2f5;
            margin: 0;
            padding: 40px 20px;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
        }
        .login-card {
            background: white;
            padding: 35px;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.1);
            width: 100%;
            max-width: 400px;
        }
        h2 {
            text-align: center;
            color: #2c3e50;
            margin-bottom: 25px;
        }
        .form-group {
            margin-bottom: 18px;
        }
        label {
            display: block;
            margin-bottom: 6px;
            font-weight: 600;
            color: #555;
        }
        input[type="password"] {
            width: 100%;
            padding: 12px;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 14px;
        }
        button {
            width: 100%;
            padding: 12px;
            border: none;
            border-radius: 6px;
            background: #007bff;
            color: white;
            font-size: 15px;
            cursor: pointer;
            font-weight: 600;
        }
        button:hover {
            background: #0056b3;
        }
        .alert {
            padding: 12px;
            border-radius: 6px;
            margin-bottom: 15px;
            font-size: 14px;
        }
        .alert-success {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        .alert-error {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
        }
        .back-link {
            display: block;
            text-align: center;
            margin-top: 15px;
            color: #007bff;
            text-decoration: none;
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="login-card">
        <h2>🔐 Login Admin</h2>
        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }}">{{ message }}</div>
                {% endfor %}
            {% endif %}
        {% endwith %}
        <form action="{{ url_for('login') }}" method="post">
            <div class="form-group">
                <label for="password">Password</label>
                <input type="password" id="password" name="password" placeholder="Masukkan password admin..." required>
            </div>
            <button type="submit">Masuk</button>
        </form>
        <a href="{{ url_for('index') }}" class="back-link">← Kembali ke Beranda</a>
    </div>
</body>
</html>
'''

HTML_TEMPLATE = '''
<!doctype html>
<html lang="id">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>QR Code Manager</title>
    <style>
        * { box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f0f2f5;
            margin: 0;
            padding: 20px;
            color: #333;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
        }
        h1 {
            text-align: center;
            color: #2c3e50;
        }
        .nav {
            text-align: right;
            margin-bottom: 15px;
        }
        .nav a {
            color: #007bff;
            text-decoration: none;
            font-weight: 600;
            font-size: 14px;
            margin-left: 15px;
        }
        .nav a:hover {
            text-decoration: underline;
        }
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
            margin-left: 8px;
        }
        .badge-admin {
            background: #d4edda;
            color: #155724;
        }
        .badge-guest {
            background: #fff3cd;
            color: #856404;
        }
        .card {
            background: white;
            padding: 25px;
            border-radius: 12px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.08);
            margin-bottom: 25px;
        }
        .form-group {
            margin-bottom: 15px;
        }
        label {
            display: block;
            margin-bottom: 6px;
            font-weight: 600;
        }
        input[type="text"],
        input[type="file"] {
            width: 100%;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 6px;
            font-size: 14px;
        }
        button {
            padding: 10px 20px;
            border: none;
            border-radius: 6px;
            background: #007bff;
            color: white;
            font-size: 14px;
            cursor: pointer;
        }
        button:hover {
            background: #0056b3;
        }
        .search-box {
            display: flex;
            gap: 10px;
            align-items: center;
        }
        .search-box input {
            flex: 1;
        }
        .alert {
            padding: 12px;
            border-radius: 6px;
            margin-bottom: 15px;
        }
        .alert-success {
            background: #d4edda;
            color: #155724;
            border: 1px solid #c3e6cb;
        }
        .alert-error {
            background: #f8d7da;
            color: #721c24;
            border: 1px solid #f5c6cb;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }
        .qr-item {
            background: white;
            border-radius: 10px;
            padding: 15px;
            text-align: center;
            box-shadow: 0 2px 6px rgba(0,0,0,0.06);
            transition: transform 0.2s;
        }
        .qr-item:hover {
            transform: translateY(-4px);
        }
        .qr-item img {
            width: 100%;
            height: 150px;
            object-fit: contain;
            border-radius: 6px;
            margin-bottom: 10px;
        }
        .qr-item a {
            text-decoration: none;
            color: #007bff;
            font-weight: 600;
        }
        .empty {
            text-align: center;
            color: #888;
            padding: 40px;
        }
        .btn-secondary {
            padding: 10px 20px;
            background: #6c757d;
            color: white;
            text-decoration: none;
            border-radius: 6px;
            display: inline-block;
            font-size: 14px;
        }
        .btn-secondary:hover {
            background: #5a6268;
        }
        .btn-delete {
            padding: 6px 12px;
            background: #dc3545;
            color: white;
            border: none;
            border-radius: 6px;
            font-size: 13px;
            cursor: pointer;
            margin-top: 8px;
        }
        .btn-delete:hover {
            background: #c82333;
        }
        .qr-item form {
            margin: 0;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="nav">
            {% if is_admin %}
                <span class="badge badge-admin">Admin</span>
                <a href="{{ url_for('logout') }}">Logout</a>
            {% else %}
                <span class="badge badge-guest">Pengunjung</span>
                <a href="{{ url_for('login') }}">Login Admin</a>
            {% endif %}
        </div>

        <h1>📷 QR Code Manager</h1>

        {% with messages = get_flashed_messages(with_categories=true) %}
            {% if messages %}
                {% for category, message in messages %}
                    <div class="alert alert-{{ category }}">{{ message }}</div>
                {% endfor %}
            {% endif %}
        {% endwith %}

        {% if is_admin %}
        <div class="card">
            <h3>Upload QR Code Baru</h3>
            <form action="{{ url_for('add_qr') }}" method="post" enctype="multipart/form-data">
                <div class="form-group">
                    <label for="name">Nama</label>
                    <input type="text" id="name" name="name" placeholder="Masukkan nama..." required>
                </div>
                <div class="form-group">
                    <label for="qr_code">File QR Code</label>
                    <input type="file" id="qr_code" name="qr_code" accept="image/png, image/jpeg, image/jpg, image/gif" required>
                </div>
                <button type="submit">Upload</button>
            </form>
        </div>
        {% else %}
        <div class="card info-text">
            Anda login sebagai pengunjung. Anda hanya dapat <strong>mencari</strong> QR code berdasarkan nama.
            <a href="{{ url_for('login') }}">Login sebagai admin</a> untuk mengupload.
        </div>
        {% endif %}

        <div class="card">
            <h3>Cari QR Code</h3>
            <form action="{{ url_for('index') }}" method="get" class="search-box">
                <input type="text" name="q" placeholder="Cari berdasarkan nama..." value="{{ query }}">
                <button type="submit">Cari</button>
                {% if query %}
                    <a href="{{ url_for('index') }}" class="btn-secondary">Reset</a>
                {% endif %}
            </form>
        </div>

        {% if qr_list %}
        <div class="card">
            <h3>{% if query %}Hasil Pencarian{% if is_admin %}: "{{ query }}"{% endif %}{% else %}Semua QR Code{% endif %}</h3>
            <div class="grid">
                {% for qr in qr_list %}
                    <div class="qr-item">
                        <a href="{{ url_for('show_qr', name=qr['name']) }}">
                            <img src="{{ url_for('uploaded_file', filename=basename(qr['file_path'])) }}" alt="{{ qr['name'] }}">
                            <div>{{ qr['name'] }}</div>
                        </a>
                        {% if is_admin %}
                        <form action="{{ url_for('delete_qr', name=qr['name']) }}" method="post" onsubmit="return confirm('Yakin ingin menghapus QR code "{{ qr['name'] }}"?');">
                            <button type="submit" class="btn-delete">🗑 Hapus</button>
                        </form>
                        {% endif %}
                    </div>
                {% endfor %}
            </div>
        </div>
        {% else %}
            {% if query %}
            <div class="card empty">Tidak ada QR code dengan nama "{{ query }}".</div>
            {% elif is_admin %}
            <div class="card empty">Belum ada QR code yang diupload.</div>
            {% endif %}
        {% endif %}
    </div>
</body>
</html>
'''

QR_DETAIL_TEMPLATE = '''
<!doctype html>
<html lang="id">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>QR Code - {{ name }}</title>
    <style>
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            text-align: center;
            padding: 40px;
            background: #f0f2f5;
        }
        .container {
            background: white;
            padding: 30px;
            border-radius: 12px;
            display: inline-block;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            max-width: 90%;
        }
        img {
            max-width: 300px;
            border-radius: 8px;
            margin: 20px 0;
        }
        a.btn {
            display: inline-block;
            margin-top: 15px;
            padding: 10px 20px;
            background: #007bff;
            color: white;
            text-decoration: none;
            border-radius: 6px;
        }
        a.btn:hover {
            background: #0056b3;
        }
        a.btn-secondary {
            background: #6c757d;
            margin-top: 10px;
        }
        a.btn-secondary:hover {
            background: #5a6268;
        }
        form.delete-form {
            margin-top: 10px;
        }
        button.btn-delete {
            padding: 10px 20px;
            background: #dc3545;
            color: white;
            border: none;
            border-radius: 6px;
            font-size: 14px;
            cursor: pointer;
        }
        button.btn-delete:hover {
            background: #c82333;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>{{ name }}</h1>
        <img src="{{ url_for('uploaded_file', filename=filename) }}" alt="QR Code">
        <br>
        <a href="{{ url_for('uploaded_file', filename=filename) }}" class="btn" download>Download QR Code</a>
        <br>
        <a href="{{ url_for('index') }}" class="btn btn-secondary">Kembali</a>
        {% if is_admin %}
        <form action="{{ url_for('delete_qr', name=name) }}" method="post" class="delete-form" onsubmit="return confirm('Yakin ingin menghapus QR code "{{ name }}"?');">
            <button type="submit" class="btn-delete">🗑 Hapus QR Code</button>
        </form>
        {% endif %}
    </div>
</body>
</html>
'''

if __name__ == '__main__':
    # host='0.0.0.0' agar bisa diakses dari perangkat lain (HP) dalam jaringan WiFi yang sama
    # PORT dari environment variable untuk kompatibilitas deployment (Render, Heroku, dll)
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=True, host='0.0.0.0', port=port)

