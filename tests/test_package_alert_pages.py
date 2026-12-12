from datetime import datetime,timedelta
import sqlite3
import pytest
from core import TZ
from package_alerts import group
from test_app import app,client,register,login
from test_offline import setup,login as operator_login
from database import DatabaseConnection


def test_alert_buckets_respect_calendar_boundaries_and_timezone():
    today=datetime(2026,12,12,tzinfo=TZ).date()
    rows=[]
    for day in (1,3,4,5,10,11,20):
        rows.append(dict(id=day,status='aguardando_retirada',notified_at=datetime.combine(today-timedelta(days=day-1),datetime.min.time(),TZ).isoformat()))
    rows += [dict(id=50,status='retirado',notified_at='2026-01-01T00:00:00-03:00'),dict(id=51,status='aguardando_retirada',notified_at=None)]
    result=group(rows,today)
    assert [r['id'] for r in result['today']]==[4]
    assert [r['id'] for r in result['late']]==[5,10]
    assert [r['id'] for r in result['expired']]==[11,20]
    # Midnight UTC still belongs to the previous calendar day in Franca.
    item=dict(id=60,status='aguardando_retirada',notified_at='2026-12-10T01:00:00+00:00')
    assert group([item],today)['today'][0]['id']==60


def seed(app):
    now=datetime.now(TZ)
    with sqlite3.connect(app.config['DATABASE']) as db:
        for tracking,day,status in [('DUEONLY',4,'aguardando_retirada'),('LATEONLY',5,'aguardando_retirada'),('EXPIREDONLY',11,'aguardando_retirada'),('DELIVERED',11,'retirado')]:
            stamp=(now-timedelta(days=day-1)).isoformat()
            db.execute("INSERT INTO packages(client_id,public_id,tracking,width,height,length,weight,category,base_price,status,created_at,notified_at) VALUES(1,?,?,10,10,10,1,'Pequeno',4.9,?,?,?)",('PCTPCA-'+tracking,tracking,status,stamp,stamp))


def test_each_card_opens_only_its_own_packages(app,client):
    register(client);login(client);seed(app)
    dashboard=client.get('/painel').text
    for kind,own in [('today','DUEONLY'),('late','LATEONLY'),('expired','EXPIREDONLY')]:
        assert 'href="/painel/alertas/'+kind+'"' in dashboard
        page=client.get('/painel/alertas/'+kind)
        assert page.status_code==200 and own in page.text
        for other in {'DUEONLY','LATEONLY','EXPIREDONLY','DELIVERED'}-{own}:
            assert other not in page.text
        assert '10 + 10 + 10 = 30 cm' in page.text and 'Ver pacote' in page.text
        assert 'Enviar lembrete pelo WhatsApp' in page.text and 'Voltar ao painel' in page.text
    assert client.get('/painel/alertas/unknown').status_code==404
    assert client.get('/painel/alertas/today?page=0').status_code==400


def test_filtered_page_paginates_and_counts_beyond_old_200_limit(app,client):
    register(client);login(client)
    stamp=(datetime.now(TZ)-timedelta(days=11)).isoformat()
    with sqlite3.connect(app.config['DATABASE']) as db:
        db.executemany("INSERT INTO packages(client_id,public_id,tracking,width,height,length,weight,category,base_price,status,created_at,notified_at) VALUES(1,?,?,10,10,10,1,'Pequeno',4.9,'aguardando_retirada',?,?)",[(f'PCTPCA-BULK{i}',f'BULK{i}',stamp,stamp) for i in range(205)])
    first=client.get('/painel/alertas/expired')
    assert '205 pacote(s)' in first.text
    assert first.text.count('class="package alert-expired"')==25
    last=client.get('/painel/alertas/expired?page=9')
    assert last.text.count('class="package alert-expired"')==5
    assert 'Nenhum pacote nesta situação.' in client.get('/painel/alertas/today').text
    assert '<strong>205</strong>' in client.get('/painel').text
    assert app.test_client().get('/painel/alertas/expired').status_code==302


def test_alert_page_requires_package_permission(setup):
    app,client=setup
    db=DatabaseConnection(app.config['DATABASE'])
    db.execute('UPDATE staff_users SET can_packages=0 WHERE id=1');db.commit();db.close()
    assert client.get('/painel/alertas/expired').status_code==403
