from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
from datetime import datetime
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# ================= LOAD ENV =================
load_dotenv()

app = Flask(__name__)

# 🔐 SECRET KEY dari .env
app.secret_key = os.getenv('SECRET_KEY', 'fallback_secret')

app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Buat folder upload jika belum ada
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ================= DATABASE =================
def init_db():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    # Tabel laporan
    c.execute('''CREATE TABLE IF NOT EXISTS laporan
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nama TEXT,
                  deskripsi TEXT,
                  foto_url TEXT,
                  status TEXT DEFAULT 'pending',
                  petugas_id INTEGER,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Tabel petugas
    c.execute('''CREATE TABLE IF NOT EXISTS petugas
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nama TEXT,
                  foto TEXT)''')
    
    # Tabel jadwal
    c.execute('''CREATE TABLE IF NOT EXISTS jadwal
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  wilayah TEXT,
                  hari TEXT,
                  jam TEXT)''')
    
    # Tabel admin
    c.execute('''CREATE TABLE IF NOT EXISTS admin
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT,
                  password TEXT)''')
    
    # 🔐 Insert admin dari .env (bukan hardcode)
    c.execute("SELECT * FROM admin WHERE username=?", (os.getenv('ADMIN_USERNAME'),))
    if not c.fetchone():
        c.execute(
            "INSERT INTO admin (username, password) VALUES (?, ?)",
            (os.getenv('ADMIN_USERNAME'), os.getenv('ADMIN_PASSWORD'))
        )
    
    conn.commit()
    conn.close()

init_db()

# ================= USER =================
@app.route('/')
def index():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM laporan")
    laporan_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM laporan WHERE status='selesai'")
    selesai_count = c.fetchone()[0]
    
    conn.close()
    return render_template('index.html', laporan_count=laporan_count, selesai_count=selesai_count)

@app.route('/upload', methods=['POST'])
def upload():
    nama = request.form['nama']
    deskripsi = request.form['deskripsi']
    foto = request.files['foto']
    
    if foto:
        filename = secure_filename(f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{foto.filename}")
        foto_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        foto.save(foto_path)
        foto_url = f"/static/uploads/{filename}"
        
        conn = sqlite3.connect('database.db')
        c = conn.cursor()
        c.execute("INSERT INTO laporan (nama, deskripsi, foto_url) VALUES (?, ?, ?)",
                  (nama, deskripsi, foto_url))
        conn.commit()
        conn.close()
        
        flash('Laporan berhasil dikirim!', 'success')
    else:
        flash('Gagal mengirim laporan', 'error')
    
    return redirect(url_for('index'))

@app.route('/laporan')
def laporan():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("""SELECT l.*, p.nama as petugas_nama 
                 FROM laporan l 
                 LEFT JOIN petugas p ON l.petugas_id = p.id 
                 ORDER BY l.created_at DESC""")
    data = c.fetchall()
    conn.close()
    
    laporans = []
    for row in data:
        laporans.append({
            'id': row[0],
            'nama': row[1],
            'deskripsi': row[2],
            'foto_url': row[3],
            'status': row[4],
            'petugas_nama': row[7] if len(row) > 7 else None
        })
    
    return render_template('laporan.html', data=laporans)

@app.route('/jadwal')
def jadwal():
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("""SELECT * FROM jadwal ORDER BY 
              CASE hari 
                WHEN 'Senin' THEN 1
                WHEN 'Selasa' THEN 2
                WHEN 'Rabu' THEN 3
                WHEN 'Kamis' THEN 4
                WHEN 'Jumat' THEN 5
                WHEN 'Sabtu' THEN 6
                WHEN 'Minggu' THEN 7
              END""")
    data = c.fetchall()
    conn.close()
    
    jadwals = [{'id': row[0], 'wilayah': row[1], 'hari': row[2], 'jam': row[3]} for row in data]
    return render_template('jadwal.html', data=jadwals)

# ================= LOGIN =================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # 🔐 Validasi dari .env (AMAN)
        if (username == os.getenv('ADMIN_USERNAME') and
            password == os.getenv('ADMIN_PASSWORD')):
            
            session['username'] = username
            flash('Login berhasil!', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Username atau password salah!', 'error')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Logout berhasil!', 'success')
    return redirect(url_for('index'))

# ================= ADMIN =================
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    
    c.execute("SELECT * FROM laporan ORDER BY created_at DESC")
    laporans = c.fetchall()
    
    c.execute("SELECT * FROM petugas")
    petugas_list = c.fetchall()
    
    c.execute("SELECT COUNT(*) FROM laporan")
    laporan_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM petugas")
    petugas_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM jadwal")
    jadwal_count = c.fetchone()[0]
    
    conn.close()
    
    laporan_data = []
    for row in laporans:
        laporan_data.append({
            'id': row[0],
            'nama': row[1],
            'deskripsi': row[2],
            'foto_url': row[3],
            'status': row[4]
        })
    
    petugas_data = [{'id': row[0], 'nama': row[1]} for row in petugas_list]
    
    return render_template('admin_dashboard.html', 
                         laporans=laporan_data,
                         petugas_list=petugas_data,
                         laporan_count=laporan_count,
                         petugas_count=petugas_count,
                         jadwal_count=jadwal_count)

@app.route('/admin/assign_petugas/<int:laporan_id>', methods=['POST'])
def assign_petugas(laporan_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    petugas_id = request.form['petugas_id']
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("UPDATE laporan SET petugas_id=?, status='proses' WHERE id=?", (petugas_id, laporan_id))
    conn.commit()
    conn.close()
    
    flash('Petugas berhasil ditugaskan!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/petugas')
def admin_petugas():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT * FROM petugas")
    petugas = c.fetchall()
    conn.close()
    
    petugas_data = [{'id': row[0], 'nama': row[1], 'foto': row[2]} for row in petugas]
    return render_template('admin_petugas.html', petugas=petugas_data)

@app.route('/admin/tambah_petugas', methods=['POST'])
def tambah_petugas():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    nama = request.form['nama']
    foto = request.files['foto']
    foto_url = None
    
    if foto:
        filename = secure_filename(f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{foto.filename}")
        foto_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        foto.save(foto_path)
        foto_url = f"/static/uploads/{filename}"
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT INTO petugas (nama, foto) VALUES (?, ?)", (nama, foto_url))
    conn.commit()
    conn.close()
    
    flash('Petugas berhasil ditambahkan!', 'success')
    return redirect(url_for('admin_petugas'))

@app.route('/admin/hapus_petugas/<int:petugas_id>', methods=['POST'])
def hapus_petugas(petugas_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("DELETE FROM petugas WHERE id=?", (petugas_id,))
    conn.commit()
    conn.close()
    
    flash('Petugas berhasil dihapus!', 'success')
    return redirect(url_for('admin_petugas'))

@app.route('/admin/jadwal')
def admin_jadwal():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("SELECT * FROM jadwal")
    jadwals = c.fetchall()
    conn.close()
    
    jadwal_data = [{'id': row[0], 'wilayah': row[1], 'hari': row[2], 'jam': row[3]} for row in jadwals]
    return render_template('admin_jadwal.html', jadwals=jadwal_data)

@app.route('/admin/tambah_jadwal', methods=['POST'])
def tambah_jadwal():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    wilayah = request.form['wilayah']
    hari = request.form['hari']
    jam = request.form['jam']
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("INSERT INTO jadwal (wilayah, hari, jam) VALUES (?, ?, ?)", (wilayah, hari, jam))
    conn.commit()
    conn.close()
    
    flash('Jadwal berhasil ditambahkan!', 'success')
    return redirect(url_for('admin_jadwal'))

@app.route('/admin/hapus_jadwal/<int:jadwal_id>', methods=['POST'])
def hapus_jadwal(jadwal_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = sqlite3.connect('database.db')
    c = conn.cursor()
    c.execute("DELETE FROM jadwal WHERE id=?", (jadwal_id,))
    conn.commit()
    conn.close()
    
    flash('Jadwal berhasil dihapus!', 'success')
    return redirect(url_for('admin_jadwal'))

# ================= RUN =================
if __name__ == '__main__':
    app.run(debug=True)