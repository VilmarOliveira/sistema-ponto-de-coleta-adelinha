from datetime import timedelta
import pytest
from text_normalization import normalize, customer_data
from plan_jobs import reminders, send_renewal_notice
from test_plan import site, create_cycle, START
from test_app import token, login, signature
from test_customer_payments import payments


def test_customer_text_preserves_acronyms_codes_and_accents():
    result=customer_data(dict(name='  joão   da silva ',residential_street='RUA AFONSO BORGES DE FREITAS',residential_district='JARDIM ADELINHA',residential_city='FRANCA',residential_state='sp',residential_complement='bloco a perto da BR-050',email=' JOAO@EXAMPLE.COM ',notes='PAGO POR PIX. CONFERIDO NO BANCO. CPF E BR-050'))
    assert result==dict(name='JOÃO DA SILVA',residential_street='Rua Afonso Borges de Freitas',residential_district='Jardim Adelinha',residential_city='Franca',residential_state='SP',residential_complement='Bloco A Perto da BR-050',email='joao@example.com',notes='Pago por pix. Conferido no banco. CPF e BR-050')
    assert normalize('password','AbC 123')=='AbC 123'
    assert normalize('tracking','abC123')=='abC123'


def test_48_and_24_hour_reminders_claim_once_and_keep_login_link(site):
    app,client,db,fake=site
    create_cycle(db,fake)
    from plan_service import parse
    end=parse(db.execute('SELECT ends_at FROM plan_cycles').fetchone()['ends_at'])
    calls=[]
    send=lambda *a,**kw:(calls.append((a,kw)) or (True,'sent'))
    assert reminders(db,app.config,end-timedelta(hours=48,seconds=1),send)==0
    assert reminders(db,app.config,end-timedelta(hours=48),send)==1
    assert reminders(db,app.config,end-timedelta(hours=25),send)==0
    assert reminders(db,app.config,end-timedelta(hours=24),send)==1
    assert reminders(db,app.config,end-timedelta(hours=1),send)==0
    assert reminders(db,app.config,end,send)==0
    assert len(calls)==2
    assert '48 horas' in calls[0][0][1] and '24 horas' in calls[1][0][1]
    assert '/plano/assinar' in calls[0][0][2]
    assert 'Entre na sua conta' in calls[0][1]['html_body']
    with client.session_transaction() as sess:sess.clear()
    response=client.get('/plano/assinar')
    assert response.location.endswith('/cliente/login')
    with client.session_transaction() as sess:assert sess['client_login_destination']=='plan'
    response=client.post('/cliente/login',data={'cpf':'52998224725','password':'senha-segura','csrf_token':token(client)})
    assert response.location.endswith('/cliente/plano')
    assert fake.creates==1  # Only the fixture's original purchase; GET never charges.


def test_manual_notice_is_authorized_logged_and_throttled(site,monkeypatch):
    app,client,db,fake=site
    create_cycle(db,fake)
    cycle=db.execute('SELECT id FROM plan_cycles').fetchone()['id']
    import notifications
    calls=[]
    monkeypatch.setattr(notifications,'send_email',lambda *a,**kw:(calls.append(a) or (True,'sent')))
    path='/painel/plano/ciclos/'+cycle+'/aviso-renovacao'
    # Customer may not trigger staff-only outbound messages.
    assert client.post(path,data={'csrf_token':token(client)}).status_code in (302,403)
    assert not calls
    login(client)
    response=client.post(path,data={'csrf_token':token(client)})
    assert response.status_code==302 and len(calls)==1
    page=client.get(response.location)
    assert page.status_code==200 and 'Envio manual' in page.text and 'Enviado' in page.text
    client.post(path,data={'csrf_token':token(client)})
    assert len(calls)==1
    assert db.execute("SELECT COUNT(*) n FROM plan_reminders WHERE day LIKE 'manual:%'").fetchone()['n']==1
    assert db.execute("SELECT COUNT(*) n FROM audit_logs WHERE action='aviso_renovacao_manual'").fetchone()['n']==2


def test_manual_and_auto_suppress_paid_renewal(site):
    app,client,db,fake=site
    create_cycle(db,fake)
    create_cycle(db,fake,START+timedelta(days=27))
    cycle=db.execute('SELECT id FROM plan_cycles ORDER BY starts_at LIMIT 1').fetchone()['id']
    ok,_=send_renewal_notice(db,app.config,START+timedelta(days=27),lambda *a,**kw:pytest.fail('Already renewed'),cycle,manual=True)
    assert not ok


def test_legacy_scheduler_claim_is_not_resent_after_update(site):
    app,client,db,fake=site
    create_cycle(db,fake)
    from plan_service import parse, iso
    cycle=db.execute('SELECT * FROM plan_cycles').fetchone()
    stamp=parse(cycle['ends_at'])-timedelta(hours=30)
    db.execute("INSERT INTO plan_reminders(cycle_id,day,state,claimed_at,sent_at) VALUES(?,?,'sent',?,?)",(cycle['id'],stamp.date().isoformat(),iso(stamp),iso(stamp)))
    db.commit()
    assert reminders(db,app.config,stamp+timedelta(minutes=15),lambda *a,**kw:pytest.fail('Legacy delivery already claimed'))==0


def test_quote_normalizes_reason_before_financial_snapshot_is_created(site):
    app,client,db,fake=site
    login(client)
    client.post('/pacotes',data=dict(client_id='1',tracking='CASEQUOTE',width='10',height='10',length='10',weight='1',csrf_token=token(client)))
    client.post('/pacotes/1/avisar',data={'csrf_token':token(client)})
    response=client.post('/painel/retirada/resumo',data={'package_ids':'1','surcharge_amount':'1','surcharge_reason':'SERVIÇO ADICIONAL CONFERIDO','csrf_token':token(client)})
    assert response.status_code==200
    assert response.json['surcharge_amount']==1
    client.post('/retiradas',data={'package_ids':'1','receiver_name':'joão da silva','receiver_document':'52998224725','document_type':'CPF','payment_method':'Dinheiro','payment_confirmed':'yes','pickup_signature':signature(),'surcharge_amount':'1','surcharge_reason':'SERVIÇO ADICIONAL CONFERIDO','csrf_token':token(client)})
    row=db.execute('SELECT surcharge_reason,receiver_name FROM pickups').fetchone()
    assert row['surcharge_reason']=='Serviço adicional conferido'
    assert row['receiver_name']=='JOÃO DA SILVA'


def test_paid_legacy_quote_keeps_original_reason_and_amount(payments):
    import json
    import pickup_payments
    from test_customer_payments import package, staff, create_pickup, signed
    app,client,db,fake=payments
    pid=package(db)
    staff(client)
    order=create_pickup(client,[pid],surcharge_amount='1',surcharge_reason='SERVIÇO EXTRA').json
    fake.records['1']['status']='paid'
    assert signed(client,'/webhooks/fastflow/retiradas/'+order['id'],'1').status_code==200
    row=db.execute('SELECT snapshot FROM pickup_payment_orders WHERE id=?',(order['id'],)).fetchone()
    old=json.loads(row['snapshot']);old['surcharge_reason']='SERVIÇO EXTRA'
    db.execute('UPDATE pickup_payment_orders SET snapshot=? WHERE id=?',(json.dumps(old),order['id']));db.commit()
    _,snapshot=pickup_payments.final_quote(db,order['id'],[pid],{'surcharge_amount':'1','surcharge_reason':'Serviço extra'})
    assert snapshot['surcharge_reason']=='SERVIÇO EXTRA' and snapshot['final_total']==5.9
    with pytest.raises(ValueError):
        pickup_payments.final_quote(db,order['id'],[pid],{'surcharge_amount':'2','surcharge_reason':'Serviço extra'})
