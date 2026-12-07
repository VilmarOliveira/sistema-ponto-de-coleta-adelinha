"""Isolated recovery: synthetic keys, local DB and captured email codes only."""
import base64
import uuid
import pytest
from test_app import token
from test_offline import setup, prepare, login, query
from database import DatabaseConnection

RAW=base64.b64encode(bytes(range(32))).decode()


def post(client,path,data):
    return client.post('/offline/api/recovery/'+path,data={'csrf_token':token(client),**data})


def enroll(client,snapshot):
    data={'id':str(uuid.uuid4()),'scope':snapshot['scope'],'key':RAW}
    response=post(client,'enroll',data)
    assert response.status_code==200,response.text
    return {'id':response.json['id'],'scope':snapshot['scope']}


@pytest.fixture
def captured(monkeypatch):
    codes=[]
    import notifications
    monkeypatch.setattr(notifications,'send_code',lambda channel,email,code:(codes.append((email,code)) or (True,'synthetic')))
    return codes


def test_recovery_requires_enrollment_code_and_single_use(setup,captured):
    app,client=setup;data=enroll(client,prepare(client))
    stored=query(app,'SELECT * FROM offline_recovery_keys')[0]
    assert stored['wrapped']!=RAW and RAW not in stored['wrapped']
    assert post(client,'verify',{**data,'code':'000000'}).status_code==400
    response=post(client,'code',data)
    assert response.status_code==200 and 'of***@example.test' in response.json['message']
    assert captured[0][0]=='offline@example.test'
    code=captured[0][1]
    assert query(app,'SELECT code_hash FROM offline_recovery_keys')[0]['code_hash']!=code
    response=post(client,'verify',{**data,'code':code})
    assert response.status_code==200 and response.json['key']==RAW
    assert 'no-store' in response.headers['Cache-Control']
    assert post(client,'verify',{**data,'code':code}).status_code==400


def test_wrong_scope_operator_email_origin_and_csrf_never_release_key(setup,captured):
    app,client=setup;snapshot=prepare(client);data=enroll(client,snapshot)
    assert client.post('/offline/api/recovery/code',data=data).status_code==400
    assert post(client,'code',{**data,'scope':'a'*64}).status_code==404
    db=DatabaseConnection(app.config['DATABASE'])
    db.execute("INSERT INTO staff_users(id,public_id,name,email,password_hash,role,created_at) VALUES(2,'ADMPCA-2','Outro','other@example.test','unused','administrador','2026-01-01')");db.commit()
    login(client,2)
    assert post(client,'code',data).status_code==404
    login(client)
    db.execute("UPDATE staff_users SET email='changed@example.test' WHERE id=1");db.commit()
    assert post(client,'code',data).status_code==404
    db.execute("UPDATE staff_users SET email='offline@example.test' WHERE id=1");db.commit();db.close()
    assert client.post('/offline/api/recovery/code',data={**data,'csrf_token':token(client)},base_url='http://other.test').status_code in (302,400,403,404)
    assert not captured


def test_wrong_codes_exhaust_attempts_expiry_and_global_send_budget(setup,captured):
    app,client=setup;snapshot=prepare(client);data=enroll(client,snapshot)
    assert post(client,'code',data).status_code==200
    code=captured[-1][1];wrong='999999' if code!='999999' else '111111'
    for _ in range(5):assert post(client,'verify',{**data,'code':wrong}).status_code==400
    assert post(client,'verify',{**data,'code':code}).status_code==400
    assert post(client,'code',data).status_code==429
    second=enroll(client,snapshot)
    assert post(client,'code',second).status_code==429  # Budget also covers another vault.
    db=DatabaseConnection(app.config['DATABASE'])
    db.execute('UPDATE offline_recovery_sends SET stamp=stamp-61');db.commit()
    assert post(client,'code',second).status_code==200
    db.execute('UPDATE offline_recovery_keys SET expires_at=0');db.commit();db.close()
    assert post(client,'verify',{**second,'code':captured[-1][1]}).status_code==400


def test_failed_delivery_never_enables_verification(setup,monkeypatch):
    app,client=setup;data=enroll(client,prepare(client))
    import notifications
    monkeypatch.setattr(notifications,'send_code',lambda *a:(False,'synthetic failure'))
    assert post(client,'code',data).status_code==503
    assert query(app,'SELECT expires_at FROM offline_recovery_keys')[0]['expires_at']==0


def test_invalid_key_and_no_individual_operator_are_rejected(setup):
    app,client=setup;snapshot=prepare(client)
    assert post(client,'enroll',{'id':str(uuid.uuid4()),'scope':snapshot['scope'],'key':'invalid'}).status_code==400
    with client.session_transaction() as sess:sess.pop('staff_user_id')
    assert post(client,'enroll',{'id':str(uuid.uuid4()),'scope':snapshot['scope'],'key':RAW}).status_code==403
