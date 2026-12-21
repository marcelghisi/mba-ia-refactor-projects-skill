import hashlib

from werkzeug.security import check_password_hash, generate_password_hash

from database import db
from utils.time import utcnow


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(50), default='user')
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def to_dict(self):
        """Nunca inclui o hash da senha: este dict vai para a resposta HTTP."""
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'role': self.role,
            'active': self.active,
            'created_at': str(self.created_at),
        }

    def set_password(self, pwd: str) -> None:
        self.password = generate_password_hash(pwd)

    def check_password(self, pwd: str) -> bool:
        """Verifica a senha e atualiza hashes legados no primeiro login válido.

        Linhas antigas usavam texto puro ou MD5 sem salt. Elas são aceitas uma
        única vez e regravadas com PBKDF2 — a migração não tranca ninguém fora.
        """
        stored = self.password or ''

        if stored.startswith(('pbkdf2:', 'scrypt:')):
            return check_password_hash(stored, pwd)

        if stored == pwd:
            self.password = generate_password_hash(pwd)
            return True

        if len(stored) == 32 and hashlib.md5(pwd.encode()).hexdigest() == stored:
            self.password = generate_password_hash(pwd)
            return True

        return False

    def is_admin(self) -> bool:
        return self.role == 'admin'
