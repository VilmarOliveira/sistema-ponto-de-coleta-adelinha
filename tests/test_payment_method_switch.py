"""Manual method switch: API verified, no external cancellation or duplicate payment."""
import pytest
from test_plan import site
from test_customer_payments import payments,staff,package,create_pickup,deliver,signed
from test_app import token
from fastflow_gateway import GatewayError


def change(client,pid,oid,method='Dinheiro',**extra):
    return client.post('/painel/retirada/trocar-modalidade',data={'csrf_token':token(client),'package_ids':[pid],
        'payment_method':method,'switch_order_ids':[oid],'confirm_switch':'yes',**extra})


@pytest.mark.parametrize('method',['Pix AI','Dinheiro'])
def test_switch_queries_api_preserves_charge_and_manual_delivery(payments,monkeypatch,method):
    app,client,db,fake=payments;staff(client);pid=package(db)
    created=create_pickup(client,[pid]).json;oid=created['id'];queries=fake.gets
    monkeypatch.setattr(fake,'cancel',lambda *a:pytest.fail('Fast cancellation not supported'))
    result=change(client,pid,oid,method)
    assert result.status_code==200,result.text
    assert fake.gets>queries and fake.creates==1
    old=db.execute('SELECT * FROM pickup_payment_orders WHERE id=?',(oid,)).fetchone()
    assert old['superseded_at'] and not old['paid_at'] and old['state']=='pending'
    assert not db.execute('SELECT 1 FROM pickup_payment_reservations').fetchone()
    assert change(client,pid,oid,method).status_code==409
    assert client.get(created['url']+'/status').json['pix_available'] is False
    done=deliver(client,[pid],method=method)
    assert done.status_code==302,done.text
    assert db.execute('SELECT payment_method FROM pickups').fetchone()['payment_method']==method
    fake.records['1']['status']='paid'
    signed(client,'/webhooks/fastflow/retiradas/'+oid,'1')
    old=db.execute('SELECT * FROM pickup_payment_orders WHERE id=?',(oid,)).fetchone()
    assert old['error_code']=='superseded_payment_review'
    assert db.execute('SELECT COUNT(*) n FROM pickups').fetchone()['n']==1


@pytest.mark.parametrize('case',['paid','under_review','unavailable','mismatch','stale','no_confirmation'])
def test_switch_does_not_release_paid_uncertain_or_changed_charge(payments,monkeypatch,case):
    _,client,db,fake=payments;staff(client);pid=package(db);oid=create_pickup(client,[pid]).json['id']
    extra={}
    if case in ('paid','under_review'):fake.records['1']['status']=case
    if case=='unavailable':
        def unavailable(*a):raise GatewayError()
        monkeypatch.setattr(fake,'get',unavailable)
    if case=='mismatch':fake.records['1']['amount']=999
    if case=='stale':extra['switch_order_ids']=['other']
    if case=='no_confirmation':extra['confirm_switch']=''
    result=change(client,pid,oid,**extra)
    assert result.status_code==409,result.text
    assert db.execute('SELECT 1 FROM pickup_payment_reservations WHERE order_id=?',(oid,)).fetchone()
    assert not db.execute('SELECT superseded_at FROM pickup_payment_orders WHERE id=?',(oid,)).fetchone()['superseded_at']
    assert not db.execute('SELECT 1 FROM pickups').fetchone()


def test_switch_requires_csrf_and_all_packages_of_charge(payments):
    _,client,db,_=payments;staff(client);a=package(db);b=package(db,number=2)
    oid=create_pickup(client,[a,b]).json['id']
    assert change(client,a,oid).status_code==409
    assert change(client,a,oid,csrf_token='wrong').status_code==400
    assert db.execute('SELECT COUNT(*) n FROM pickup_payment_reservations').fetchone()['n']==2
