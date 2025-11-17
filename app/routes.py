from flask import render_template, request, redirect, session, jsonify, flash, Response, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import csv, os, io

from app import db
from app.models import User, Ruangan, Barang, Peminjaman
from app.utils import allowed_file, cari_tanggal_kosong
from app.config import Config


def register_routes(app):

    # ======================
    # LOGIN
    # ======================
    @app.route('/')
    def index():
        return render_template('login.html')

    @app.route('/login', methods=['POST'])
    def login():
        u = request.form['username']
        p = request.form['password']

        user = User.query.filter_by(username=u).first()

        if user and check_password_hash(user.password, p):
            session['username'] = user.username
            session['role'] = user.role
            session['user_id'] = user.id

            return redirect('/admin' if user.role == 'admin' else '/user/peminjaman')

        return "Login gagal", 401

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect('/')


    # ======================
    # USER
    # ======================
    @app.route('/user/peminjaman', methods=['GET', 'POST'])
    def user_peminjaman():
        if session.get('role') not in ['mahasiswa', 'dosen']:
            return redirect('/')

        ruangan = Ruangan.query.all()
        barang = Barang.query.all()

        if request.method == 'POST':
            tanggal = datetime.strptime(request.form['tanggal'], '%Y-%m-%d').date()

            if tanggal < datetime.now().date() + timedelta(days=3):
                flash('Minimal 3 hari ke depan', 'Error')
                return redirect('/user/peminjaman')

            ruangan_id = request.form['ruangan_id']
            barang_id = request.form['barang_id']

            tanggal_alternatif = cari_tanggal_kosong(Peminjaman, ruangan_id, tanggal)

            p = Peminjaman(
                user_id=session['user_id'],
                ruangan_id=ruangan_id,
                barang_id=barang_id,
                tanggal_pinjam=tanggal_alternatif,
                status="pending"
            )
            db.session.add(p)
            db.session.commit()

            flash('Peminjaman diajukan', 'success')
            return redirect('/user/status')

        return render_template('user_peminjaman.html', ruangan=ruangan, barang=barang)


    @app.route('/user/status')
    def user_status():
        if session.get('role') not in ['mahasiswa', 'dosen']:
            return redirect('/')

        data = Peminjaman.query.filter_by(user_id=session['user_id']).all()
        return render_template('user_status.html', peminjaman=data)


    # ======================
    # ADMIN
    # ======================
    @app.route('/admin')
    def admin_dashboard():
        if session.get('role') != 'admin':
            return redirect('/')

        ruangans = Ruangan.query.all()
        barangs = Barang.query.all()
        peminjamans = Peminjaman.query.all()

        return render_template('admin_dashboard.html',
                               ruangans=ruangans,
                               barangs=barangs,
                               peminjamans=peminjamans)


    @app.route('/admin/peminjaman', methods=['GET', 'POST'])
    def admin_peminjaman():
        if session.get('role') != 'admin':
            return redirect('/')

        if request.method == 'POST':
            pid = request.form.get('peminjaman_id')
            status = request.form.get('status')

            p = Peminjaman.query.get(pid)
            p.status = status
            db.session.commit()

        data = Peminjaman.query.all()
        return render_template('admin_list_peminjaman.html', data=data)


    @app.route('/admin/peminjaman/delete/<int:id>')
    def delete_peminjaman(id):
        p = Peminjaman.query.get(id)
        db.session.delete(p)
        db.session.commit()
        flash("Dihapus", "success")
        return redirect('/admin/peminjaman')


    @app.route('/admin/peminjaman/edit/<int:id>', methods=['GET', 'POST'])
    def edit_peminjaman(id):
        p = Peminjaman.query.get(id)
        users = User.query.all()
        ruangans = Ruangan.query.all()
        barangs = Barang.query.all()

        if request.method == 'POST':
            p.user_id = request.form.get('user_id')
            p.ruangan_id = request.form.get('ruangan_id')
            p.barang_id = request.form.get('barang_id')
            p.status = request.form.get('status')
            p.tanggal_pinjam = datetime.strptime(request.form['tanggal_pinjam'], '%Y-%m-%d').date()
            db.session.commit()

            flash("Diperbarui", "success")
            return redirect('/admin/peminjaman')

        return render_template('admin_edit_peminjaman.html',
                               peminjaman=p, users=users,
                               ruangans=ruangans, barangs=barangs)


    # ======================
    # UPLOAD FILE
    # ======================
    @app.route('/admin/upload_disposisi/<int:id>', methods=['POST'])
    def upload_disposisi(id):
        file = request.files.get('file')
        if not file:
            flash("Tidak ada file", 'error')
            return redirect('/admin/peminjaman')

        if not allowed_file(file.filename, Config.ALLOWED_EXTENSIONS):
            flash("File tidak valid", 'error')
            return redirect('/admin/peminjaman')

        filename = secure_filename(file.filename)
        save_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        file.save(save_path)

        p = Peminjaman.query.get(id)
        p.surat_disposisi = filename
        db.session.commit()

        flash("Upload berhasil", "success")
        return redirect('/admin/peminjaman')


    @app.route('/uploads/<filename>')
    def uploaded_file(filename):
        return send_from_directory(Config.UPLOAD_FOLDER, filename)


    # ======================
    # API KALENDER
    # ======================
    @app.route('/api/peminjaman')
    def api_peminjaman():
        all_p = Peminjaman.query.all()
        output = []
        for p in all_p:
            output.append({
                "title": f"{p.ruangan.nama} - {p.user.nama}",
                "start": p.tanggal_pinjam.isoformat(),
                "status": p.status
            })
        return jsonify(output)


    @app.route('/api/ruangan-kosong')
    def api_ruangan_kosong():
        tanggal_str = request.args.get('tanggal')
        if not tanggal_str:
            return jsonify([])

        tanggal = datetime.strptime(tanggal_str, '%Y-%m-%d').date()

        all_ruang = Ruangan.query.all()
        terpakai = [p.ruangan_id for p in Peminjaman.query.filter_by(tanggal_pinjam=tanggal).all()]

        kosong = [r for r in all_ruang if r.id not in terpakai]
        return jsonify([{"id": r.id, "nama": r.nama} for r in kosong])


    @app.route('/calendar')
    def calendar():
        return render_template('calendar.html')
