from app import db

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
