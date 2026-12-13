import sqlite3
from package_measures import summary
from test_app import app, client, register, login, token, signature
from test_offline import setup,prepare,event,sync,query
from test_offline_import import apply,modern_pickup

SMALL='Pequeno — 20 + 30 + 30 = 80 cm — 10 kg'


def test_summary_uses_addition_and_never_invents_missing_values():
    assert summary(dict(category='Pequeno',length=30,width=30,height=20,weight=10))==SMALL
    assert summary(dict(category='Grande',length=60,width=50,height=40,weight=20))=='Grande — 40 + 50 + 60 = 150 cm — 20 kg'
    missing=summary(dict(category='Pequeno',length=None,width=None,height=None,weight=None))
    assert missing=='Pequeno — Medidas não registradas — Peso não registrado'
    assert '0 cm' not in missing and '0 kg' not in missing
    assert summary(dict(package_category='Grande',package_height=40,package_width=50,package_length=60,package_weight=20))=='Grande — 40 + 50 + 60 = 150 cm — 20 kg'


def test_pages_and_receipts_keep_measurements_recorded_at_pickup(app,client):
    register(client);login(client)
    client.post('/pacotes',data=dict(client_id='1',tracking='MEASURES001',width='30',height='20',length='30',weight='10',csrf_token=token(client)))
    for path in ('/painel','/painel/pacotes/1','/painel/pacotes/1/editar','/painel/pacotes/1/excluir','/painel/clientes/1'):
        response=client.get(path)
        assert response.status_code==200,(path,response.status_code)
        assert SMALL in response.text,path
        if path in ('/painel','/painel/pacotes/1/editar'):
            names=[response.text.index('name="'+field+'"') for field in ('height','width','length')]
            assert names==sorted(names)
    client.post('/pacotes/1/avisar',data={'csrf_token':token(client)})
    client.post('/retiradas',data={'package_ids':'1','receiver_name':'Pessoa Ficticia','receiver_document':'52998224725','document_type':'CPF','pickup_signature':signature(),'payment_method':'Dinheiro','payment_confirmed':'yes','csrf_token':token(client)})
    with sqlite3.connect(app.config['DATABASE']) as db:
        assert db.execute('SELECT package_length,package_width,package_height,package_weight FROM pickup_packages').fetchone()==(30,30,20,10)
        db.execute("UPDATE packages SET length=60,width=50,height=40,weight=20,category='Grande' WHERE id=1")
    for path in ('/painel','/painel/pacotes/1','/painel/retiradas/historico?filtro=todas','/painel/retiradas/historico/1'):
        response=client.get(path)
        assert response.status_code==200 and SMALL in response.text,path
    pdf=client.get('/comprovantes/1/pacotes/1.pdf')
    assert pdf.status_code==200 and b'20 + 30 + 30 = 80 cm' in pdf.data
    other=app.test_client()
    with other.session_transaction() as sess:sess.update(client_id=1,client_session_version=1)
    for path in ('/cliente/pacotes/1','/cliente/comprovantes/1','/cliente?aba=historico'):
        response=other.get(path)
        assert response.status_code==200 and SMALL in response.text,path


def test_legacy_receipt_identifies_existing_registration_values(app,client):
    register(client);login(client)
    client.post('/pacotes',data=dict(client_id='1',tracking='LEGACYMEASURES',width='30',height='20',length='30',weight='10',csrf_token=token(client)))
    client.post('/pacotes/1/avisar',data={'csrf_token':token(client)})
    client.post('/retiradas',data={'package_ids':'1','receiver_name':'Pessoa Ficticia','receiver_document':'52998224725','document_type':'CPF','pickup_signature':signature(),'payment_method':'Dinheiro','payment_confirmed':'yes','csrf_token':token(client)})
    with sqlite3.connect(app.config['DATABASE']) as db:
        db.execute('UPDATE pickup_packages SET package_length=NULL,package_width=NULL,package_height=NULL,package_weight=NULL')
    response=client.get('/painel/pacotes/1')
    assert SMALL+' (medidas do cadastro)' in response.text


def test_offline_import_freezes_dimensions_and_history_prepares_them(setup):
    app,client=setup;snapshot=prepare(client);pickup=modern_pickup(snapshot)
    assert sync(client,snapshot,[pickup]).status_code==200
    response=apply(client,snapshot,[pickup])
    assert response.json['results'][0]['state']=='linked',response.text
    row=query(app,'SELECT package_length,package_width,package_height,package_weight FROM pickup_packages')[0]
    assert tuple(row[k] for k in ('package_length','package_width','package_height','package_weight'))==(10,10,10,1)
    history=prepare(client)['history']
    assert history[0]['packages'][0]['measure_summary']=='Pequeno — 10 + 10 + 10 = 30 cm — 1 kg'
