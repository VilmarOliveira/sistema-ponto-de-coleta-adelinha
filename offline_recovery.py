"""Operator-bound escrow for local encryption keys; never stores local passwords."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import uuid
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import jsonify, request


def init_schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS offline_recovery_sends (
        id TEXT PRIMARY KEY,operator_id BIGINT NOT NULL REFERENCES staff_users(id),stamp BIGINT NOT NULL)''')
    db.execute('CREATE INDEX IF NOT EXISTS idx_offline_recovery_sends ON offline_recovery_sends(operator_id,stamp)')
    db.execute('''CREATE TABLE IF NOT EXISTS offline_recovery_keys (
        id TEXT PRIMARY KEY,scope TEXT NOT NULL,origin TEXT NOT NULL,
        operator_id BIGINT NOT NULL REFERENCES staff_users(id),email TEXT NOT NULL,
        wrapped TEXT NOT NULL,created_at TEXT NOT NULL,
        code_hash TEXT,expires_at BIGINT NOT NULL DEFAULT 0,attempts INTEGER NOT NULL DEFAULT 0,
        sent_at BIGINT NOT NULL DEFAULT 0,sends INTEGER NOT NULL DEFAULT 0,
        window_start BIGINT NOT NULL DEFAULT 0)''')


def install(bp, app, db, authorized, identity, now):
    def email(staff):
        return (staff['email'] or '').strip().lower()

    def secret():
        return hashlib.sha256(b'adelinha-offline-escrow-v1\0'+str(app.config['SECRET_KEY']).encode()).digest()

    def aad(ident,scope,origin,address,operator):
        return ('offline-recovery-v1|'+ident+'|'+scope+'|'+origin+'|'+address+'|'+str(operator)).encode()

    def code_hash(ident,address,code):
        return hmac.new(secret(),('otp|'+ident+'|'+address+'|'+code).encode(),hashlib.sha256).hexdigest()

    def owner(staff):
        if request.form.get('scope')!=identity(staff)['scope']:
            return None
        return db().execute('SELECT * FROM offline_recovery_keys WHERE id=? AND scope=? AND operator_id=? AND origin=? AND email=?',
            (request.form.get('id','')[:80],identity(staff)['scope'],staff['id'],request.host_url.rstrip('/'),email(staff))).fetchone()

    @bp.post('/api/recovery/enroll')
    @authorized
    def enroll(staff):
        if request.form.get('scope')!=identity(staff)['scope']:
            return jsonify(error='Use a conta e o ambiente da preparação.'),403
        address=email(staff)
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',address):
            return jsonify(error='Cadastre um e-mail válido para este operador antes de habilitar a recuperação.'),400
        try:
            ident=str(uuid.UUID(request.form.get('id','')))
            raw=base64.b64decode(request.form.get('key','')[:200],validate=True)
            if len(raw)!=32:raise ValueError()
        except (ValueError,TypeError):
            return jsonify(error='Chave de recuperação inválida.'),400
        scope=identity(staff)['scope'];origin=request.host_url.rstrip('/')
        nonce=os.urandom(12)
        wrapped=base64.b64encode(nonce+AESGCM(secret()).encrypt(nonce,raw,aad(ident,scope,origin,address,staff['id']))).decode()
        inserted=db().execute('''INSERT INTO offline_recovery_keys(id,scope,origin,operator_id,email,wrapped,created_at)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id''',
            (ident,scope,origin,staff['id'],address,wrapped,now().isoformat())).fetchone()
        db().commit()
        if not inserted:return jsonify(error='Identificador já utilizado. Tente habilitar novamente.'),409
        return jsonify(id=ident,message='Recuperação por e-mail habilitada neste aparelho.')

    @bp.post('/api/recovery/code')
    @authorized
    def issue(staff):
        db().commit();db().begin_write()
        db().execute('SELECT id FROM staff_users WHERE id=?'+(' FOR UPDATE' if db().postgres else ''),(staff['id'],)).fetchone()
        row=owner(staff)
        if not row:
            db().commit()
            return jsonify(error='Recuperação não habilitada para este operador, e-mail ou ambiente.'),404
        stamp=int(now().timestamp());code=f'{secrets.randbelow(1000000):06d}'
        budget=db().execute('SELECT COUNT(*) AS n,MAX(stamp) AS latest FROM offline_recovery_sends WHERE operator_id=? AND stamp>?',(staff['id'],stamp-900)).fetchone()
        if budget['n']>=3 or (budget['latest'] is not None and budget['latest']>stamp-60):
            db().commit()
            return jsonify(error='Aguarde 1 minuto entre envios. Limite de 3 códigos a cada 15 minutos.'),429
        reserved=db().execute('''UPDATE offline_recovery_keys SET code_hash=?,expires_at=?,attempts=0,sent_at=?,
            sends=CASE WHEN window_start<=? THEN 1 ELSE sends+1 END,
            window_start=CASE WHEN window_start<=? THEN ? ELSE window_start END
            WHERE id=? AND sent_at<=? AND (sends<3 OR window_start<=?) RETURNING id''',
            (code_hash(row['id'],row['email'],code),stamp+600,stamp,stamp-900,stamp-900,stamp,row['id'],stamp-60,stamp-900)).fetchone()
        if reserved:db().execute('INSERT INTO offline_recovery_sends(id,operator_id,stamp) VALUES(?,?,?)',(str(uuid.uuid4()),staff['id'],stamp))
        db().commit()
        if not reserved:return jsonify(error='Aguarde 1 minuto entre envios. Limite de 3 códigos a cada 15 minutos.'),429
        from notifications import send_code
        try:sent,_=send_code('email',row['email'],code)
        except Exception:sent=False
        if not sent:
            db().execute('UPDATE offline_recovery_keys SET expires_at=0 WHERE id=?',(row['id'],));db().commit()
            return jsonify(error='Não foi possível enviar o código. Confira o e-mail do operador e tente novamente mais tarde.'),503
        local,domain=row['email'].split('@',1)
        return jsonify(message='Código enviado para '+local[:2]+'***@'+domain+'. Válido por 10 minutos.')

    @bp.post('/api/recovery/verify')
    @authorized
    def verify(staff):
        record=owner(staff)
        if not record:return jsonify(error='Use a conta, e-mail e ambiente usados para habilitar a recuperação.'),404
        stamp=int(now().timestamp())
        db().commit();db().begin_write()
        row=db().execute('''UPDATE offline_recovery_keys SET attempts=attempts+1
            WHERE id=? AND expires_at>? AND attempts<5 RETURNING *''',(record['id'],stamp)).fetchone()
        code=request.form.get('code','')
        valid=bool(row and re.fullmatch('[0-9]{6}',code) and row['code_hash'] and hmac.compare_digest(row['code_hash'],code_hash(row['id'],row['email'],code)))
        if not valid:
            db().commit()
            return jsonify(error='Código inválido ou expirado. Após 5 tentativas, solicite outro código.'),400
        try:
            blob=base64.b64decode(row['wrapped'],validate=True)
            raw=AESGCM(secret()).decrypt(blob[:12],blob[12:],aad(row['id'],row['scope'],row['origin'],row['email'],row['operator_id']))
        except Exception:
            db().rollback()
            return jsonify(error='Recuperação indisponível. Os dados locais não foram alterados.'),409
        db().execute('UPDATE offline_recovery_keys SET expires_at=0,code_hash=NULL WHERE id=?',(row['id'],));db().commit()
        return jsonify(key=base64.b64encode(raw).decode())
