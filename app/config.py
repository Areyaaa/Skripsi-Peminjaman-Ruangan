import os

class Config:
    SECRET_KEY = 'your_secret_key_here'
    SQLALCHEMY_DATABASE_URI = 'mysql://root:@localhost'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join('app', 'uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
