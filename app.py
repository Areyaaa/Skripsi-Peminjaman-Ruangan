from flask import Flask, render_template, request, redirect, session, jsonify, flash, make_response, Response, send_from_directory
from datetime import datetime, timedelta
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
import csv, io, os


app = Flask(__name__)
app.secret_key = 'rahasia'

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# KONFIGURASI DATABASE MYSQL
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql://root:root@localhost/db_peminjaman'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# MODEL DATABASE
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100))
    username = db.Column(db.String(50), unique=True)
    password = db.Column(db.String(255))
    role = db.Column(db.String(20))

class Ruangan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100))
    kapasitas = db.Column(db.Integer)

class Barang(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100))
    jumlah = db.Column(db.Integer)
    deskripsi = db.Column(db.String(255))

class Peminjaman(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    ruangan_id = db.Column(db.Integer, db.ForeignKey('ruangan.id'))
    barang_id = db.Column(db.Integer, db.ForeignKey('barang.id'))
    tanggal_pinjam = db.Column(db.Date)
    status = db.Column(db.String(20))
    surat_disposisi = db.Column(db.String(255), nullable=True)


    user = db.relationship('User')
    ruangan = db.relationship('Ruangan')
    barang = db.relationship('Barang')


def get_next_available_date(start_date):
    date = datetime.strptime(start_date, '%Y-%m-%d')
    while date.strftime('%Y-%m-%d') in calendar_data:
        date += timedelta(days=1)
    return date.strftime('%Y-%m-%d')

def cari_tanggal_kosong(ruangan_id, tanggal_awal):
    max_check = 30
    tanggal = tanggal_awal

    for _ in range(max_check):
        ada_peminjam = Peminjaman.query.filter_by(
            tanggal_pinjam=tanggal,
            ruangan_id=ruangan_id
        ).first()
        if not ada_peminjam:
            return tanggal
        tanggal += timedelta(days=3)
    return None


@app.route('/')
def index():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']


    user = User.query.filter_by(username=username).first()
    print(user.password, password, type(user.password), type(password), check_password_hash(user.password, password))

    if user and check_password_hash(user.password, password):
        session['username'] = user.username
        session['role'] = user.role
        session['user_id'] = user.id
        print("Login Berhasil")

    if user.role == 'admin':
        return redirect('/admin')
    else:
        return redirect('/user/peminjaman')

    return "Login gagal: Username atau password salah", 401

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

@app.route('/dashboard')
def dashboard():
  if 'username' not in session:
    return redirect('/')

  data = Peminjaman.query.filter_by(user_id=session['user_id']).order_by(Peminjaman.tanggal_pinjam.desc()).all()
  peminjaman_data = Peminjaman.query.all()
  events = []
  for p in peminjaman_data:
    events.append({
      'id': p.id,
      'title': p.user.nama, # diperbaiki di sini
      'start': p.tanggal_pinjam.strftime('%Y-%m-%d'),
      'end': p.tanggal_kembali.strftime('%Y-%m-%d') if hasattr(p, 'tanggal_kembali') and p.tanggal_kembali else None,
    })

  return render_template(
    'dashboard.html',
    user=session.get('username', ''),
    role=session.get('role', ''),
 events=events # <- penting!
 )

# USER - PEMINJAMAN

@app.route('/user/peminjaman', methods=['GET', 'POST']) 
def user_peminjaman():
    try:
        if session.get('role') not in ['mahasiswa', 'dosen']:
            return redirect('/')

        data = Peminjaman.query.filter_by(user_id=session['user_id']).order_by(Peminjaman.tanggal_pinjam.desc()).all()
        events = Peminjaman.query.all()
        ruangan = Ruangan.query.all()
        barang = Barang.query.all()

        if request.method == 'POST':
            tanggal = datetime.strptime(request.form['tanggal'], '%Y-%m-%d').date()
            ruangan_id = request.form['ruangan_id']
            barang_id = request.form['barang_id']
            status = 'pending'

            if tanggal <= datetime.now().date():
                flash('Tanggal harus minimal besok.', 'Error')
                print("ini flash")
                return redirect('/user/peminjaman')


            if tanggal < datetime.now().date() + timedelta(days=3):
                flash('Peminjaman hanya bisa dilakukan minimal 3 hari ke depan.', 'Error')
                return redirect('/user/peminjaman')

            ada_peminjam = Peminjaman.query.filter_by(
                tanggal_pinjam=tanggal,
                ruangan_id=ruangan_id
            ).first()

            if ada_peminjam:
                tanggal_alternatif = cari_tanggal_kosong(ruangan_id, tanggal + timedelta(days=3))
                if tanggal_alternatif:
                    flash(f"Ruangan sudah terpakai. Coba tanggal alternatif: {tanggal_alternatif.strftime('%Y-%m-%d')}", 'Error')
                else:
                    flash("Ruangan tidak tersedia selama 30 hari ke depan.", 'Error')
                return redirect('/user/peminjaman')

            # Simpan peminjaman
            peminjaman = Peminjaman(
                user_id=session['user_id'],
                ruangan_id=ruangan_id,
                barang_id=barang_id,
                tanggal_pinjam=tanggal_alternatif,
                status=status
            )
            db.session.add(peminjaman)
            db.session.commit()
            flash('Peminjaman berhasil diajukan!', 'Success')
            return redirect('/user/status')

        return render_template(
            'user_peminjaman.html', 
            ruangan=ruangan, 
            barang=barang,
            user=session.get('username', ''),
            role=session.get('role', ''),
            events=events
        )

    except Exception as e:
        import traceback
        traceback.print_exc()
        return f"Terjadi kesalahan: {e}", 500

@app.route('/user/status')
def user_status():
    if session.get('role') not in ['mahasiswa', 'dosen']:
        return redirect('/')

    data = Peminjaman.query.filter_by(user_id=session['user_id']).order_by(Peminjaman.tanggal_pinjam.desc()).all()
    events = Peminjaman.query.all()

    return render_template(
        'user_status.html', 
        peminjaman=data,
        user=session.get('username', ''),
        role=session.get('role', ''),
        events=events   
        )

# ADMIN - DASHBOARD

@app.route('/admin', methods=['GET', 'POST'])
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect('/')
    if request.method == 'POST':
        if 'nama_ruangan' in request.form:
            r = Ruangan(nama=request.form['nama_ruangan'], kapasitas=request.form['kapasitas_ruangan'])
            db.session.add(r)
        elif 'nama_barang' in request.form:
            b = Barang(nama=request.form['nama_barang'], deskripsi=request.form['deskripsi_barang'])
            db.session.add(b)
        db.session.commit()
        return redirect('/admin')

    data = Peminjaman.query.filter_by(user_id=session['user_id']).order_by(Peminjaman.tanggal_pinjam.desc()).all()
    peminjaman_data = Peminjaman.query.all()

    events = []
    for p in peminjaman_data:
        print(p.tanggal_pinjam, p.ruangan, p.barang)
        events.append({
            "title": f"{p.ruangan.nama} - {p.barang.nama}",
            "start": p.tanggal_pinjam.strftime('%Y-%m-%d'),
            "color": "#3788d8" if p.status == "disetujui" else "#ff9f89"
        })

    ruangans = Ruangan.query.all()
    barangs = Barang.query.all()
    peminjamans = Peminjaman.query.all()
    return render_template('admin_dashboard.html', ruangans=ruangans, barangs=barangs, peminjamans=peminjamans)

@app.route('/admin/peminjaman', methods=['GET', 'POST'])
def admin_peminjaman():
    if session.get('role') != 'admin':
        return redirect('/')

    if request.method == 'POST':
        # Form update status peminjaman
        peminjaman_id = request.form.get('peminjaman_id')
        new_status = request.form.get('status')

        peminjaman = Peminjaman.query.get_or_404(peminjaman_id)
        peminjaman.status = new_status
        db.session.commit()
        return redirect('/admin/peminjaman')


    data = Peminjaman.query.order_by(Peminjaman.tanggal_pinjam.desc()).all()
    return render_template('admin_list_peminjaman.html', data=data)

@app.route('/admin_barang', methods=['GET', 'POST'])
def admin_barang():

    if request.method == 'POST':
        # Tambah ruangan
        if 'nama_ruangan' in request.form and 'kapasitas_ruangan' in request.form:
            ruangan_baru = {
                'nama': request.form['nama_ruangan'],
                'kapasitas': request.form['kapasitas_ruangan']
            }
            ruangan_list.append(ruangan_baru)
            flash('Ruangan berhasil ditambahkan!', 'success')

        # Tambah barang
        elif 'nama_barang' in request.form and 'deskripsi_barang' in request.form:
            barang_baru = {
                'nama': request.form['nama_barang'],
                'deskripsi': request.form['deskripsi_barang']
            }
            barang_list.append(barang_baru)
            flash('Barang berhasil ditambahkan!', 'success')

        return render_template('admin_barang.html', ruangan=ruangan_list, barang=barang_list)

    ruangan_list = Ruangan.query.all()
    barang_list = Barang.query.all()

    return render_template('admin_barang.html', ruangan=ruangan_list, barang=barang_list)

@app.route('/admin/peminjaman/set_status/<int:id>', methods=['POST'])
def set_status(id):
    if session.get('role') != 'admin':
        return redirect('/')
    status = request.form.get('status')
    peminjaman = Peminjaman.query.get_or_404(id)
    peminjaman.status = status
    db.session.commit()
    return redirect('/admin/peminjaman')

# RUTE UNTUK PROSES HAPUS PEMINJAMAN
@app.route('/admin/peminjaman/delete/<int:id>', methods=['GET'])
def admin_delete_peminjaman(id):
    if session.get('role') != 'admin':
        flash('Aksi tidak diizinkan.', 'danger')
        return redirect('/')

    peminjaman_to_delete = Peminjaman.query.get_or_404(id)
    db.session.delete(peminjaman_to_delete)
    db.session.commit()
    
    flash('Data peminjaman berhasil dihapus.', 'success')
    return redirect('/admin/peminjaman')

# RUTE UNTUK FORM EDIT DAN PROSES PERUBAHAN
@app.route('/admin/peminjaman/edit/<int:id>', methods=['GET', 'POST'])
def admin_edit_peminjaman(id):
    if session.get('role') != 'admin':
        return redirect('/')

    peminjaman = Peminjaman.query.get_or_404(id)

    if request.method == 'POST':
        peminjaman.user_id = request.form.get('user_id')
        peminjaman.barang_id = request.form.get('barang_id')
        peminjaman.ruangan_id = request.form.get('ruangan_id')
        peminjaman.status = request.form.get('status')
        tanggal_str = request.form.get('tanggal_pinjam')
        peminjaman.tanggal_pinjam = datetime.strptime(tanggal_str, '%Y-%m-%d').date()

        db.session.commit()
        flash('Data peminjaman berhasil diperbarui.', 'success')
        return redirect('/admin/peminjaman')

    # Untuk GET request, ambil data master untuk dropdown
    users = User.query.all()
    ruangans = Ruangan.query.all()
    barangs = Barang.query.all()
    
    # Render template form edit
    return render_template('admin_edit_peminjaman.html', 
                           peminjaman=peminjaman, 
                           users=users, 
                           ruangans=ruangans, 
                           barangs=barangs)

# RPOUTE UNTUK DOWNLOAD DAFTAR PEMINJAM
@app.route('/admin/download_peminjaman')
def download_peminjaman():
    peminjamans = Peminjaman.query.all()

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow(['Nama User', 'Nama Ruangan', 'Tanggal Pinjam', 'Status'])

    # Data
    for p in peminjamans:
        writer.writerow([
            p.user.nama,
            p.ruangan.nama,
            p.tanggal_pinjam.strftime('%Y-%m-%d'),
            p.status
        ])

    output.seek(0)

    return Response(output, mimetype='text/csv',
                    headers={"Content-Disposition": "attachment;filename=daftar_peminjam.csv"})

# ROUTE UPLOADS SURAT
@app.route('/admin/upload_disposisi/<int:peminjaman_id>', methods=['POST'])
def upload_disposisi(peminjaman_id):
    if 'file' not in request.files:
        flash("Tidak ada bagian file", 'error')
        return redirect(request.url) # Atau halaman list peminjaman

    file = request.files['file']

    if file.filename == '':
        flash('Tidak ada file yang dipilih', 'error')
        return redirect(request.url)

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)

        upload_folder = 'uploads'
        if not os.path.exists(upload_folder):
            os.makedirs(upload_folder)

        file_path = os.path.join(upload_folder, filename)
        file.save(file_path)

        # Simpan filename ke database
        peminjaman = Peminjaman.query.get_or_404(peminjaman_id)
        peminjaman.surat_disposisi = filename # Simpan hanya nama file, bukan path lengkap
        db.session.commit()

        flash('Surat disposisi berhasil diunggah dan disimpan!', 'success')
        return redirect('/admin/peminjaman')
    else:
        flash("Jenis file tidak valid. Hanya PDF, DOC, DOCX yang diizinkan.", 'error')
        return redirect(request.url)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# API - KALENDER & CEK KOSONG
@app.route('/api/peminjaman')
def api_peminjaman():
    peminjaman = Peminjaman.query.all()
    events = []
    for p in peminjaman:
        warna = '#28a745' if p.status == 'approved' else '#ffc107' if p.status == 'pending' else '#dc3545'
        events.append({
            'title': f"{p.ruangan.nama} - {p.user.nama}",
            'start': p.tanggal_pinjam.isoformat(),
            'status': p.status,
            'color': warna,
            'tooltip': f"Status: {p.status}, Oleh: {p.user.nama}"
        })
    return jsonify(events)


@app.route('/api/ruangan-kosong')
def api_ruangan_kosong():
    tanggal = request.args.get('tanggal')
    if not tanggal:
        return jsonify([])
    tanggal_obj = datetime.strptime(tanggal, '%Y-%m-%d').date()
    semua = Ruangan.query.all()
    terpakai = db.session.query(Peminjaman.ruangan_id).filter(Peminjaman.tanggal_pinjam == tanggal_obj).all()
    id_terpakai = [r[0] for r in terpakai]
    kosong = [r for r in semua if r.id not in id_terpakai]
    return jsonify([{'id': r.id, 'nama': r.nama} for r in kosong])

@app.route('/calender')
def calender():
    return render_template('calendar.html')



if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)