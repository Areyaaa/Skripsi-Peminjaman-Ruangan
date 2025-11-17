from datetime import datetime, timedelta

def allowed_file(filename, allowed_ext):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_ext

def cari_tanggal_kosong(model, ruangan_id, tanggal_awal):
    max_check = 30
    tanggal = tanggal_awal

    for _ in range(max_check):
        ada = model.query.filter_by(
            tanggal_pinjam=tanggal,
            ruangan_id=ruangan_id
        ).first()

        if not ada:
            return tanggal

        tanggal += timedelta(days=3)

    return None
