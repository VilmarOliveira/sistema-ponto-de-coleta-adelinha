import sqlite3
from datetime import datetime,timedelta
from core import TZ
from test_app import app,client,register,login
from test_package_alert_pages import seed
from test_offline import setup
from database import DatabaseConnection


def test_catalog_filters_and_search_keep_package_details(app,client):
    register(client);login(client);seed(app)
    page=client.get('/painel/pacotes')
    assert page.status_code==200
    assert 'Todos (4)' in page.text and 'Aguardando retirada (3)' in page.text
    assert 'Retirados (1)' in page.text and '10 + 10 + 10 = 30 cm' in page.text
    for kind,own in [('today','DUEONLY'),('late','LATEONLY'),('expired','EXPIREDONLY'),('picked','DELIVERED')]:
        body=client.get('/painel/pacotes?status='+kind).text
        assert own in body
        for other in {'DUEONLY','LATEONLY','EXPIREDONLY','DELIVERED'}-{own}:assert other not in body
    assert 'PCTPCA-DUEONLY' in client.get('/painel/pacotes?q=dueonly').text
    assert 'LATEONLY' not in client.get('/painel/pacotes?q=dueonly').text
    assert 'Todos (4)' in client.get('/painel/pacotes?q=529.982.247-25').text
    assert 'Todos (4)' in client.get('/painel/pacotes?q=cliente').text
    assert 'Nenhum pacote encontrado.' in client.get('/painel/pacotes?q=%25').text
    assert 'href="/painel/pacotes"' in client.get('/painel').text
    assert client.get('/painel/pacotes?status=invalid').status_code==400
    assert client.get('/painel/pacotes?page=0').status_code==400
    assert client.get('/painel/pacotes?page=bad').status_code==400
    assert app.test_client().get('/painel/pacotes').status_code==302


def test_catalog_pagination_and_unnotified(app,client):
    register(client);login(client)
    stamp=datetime.now(TZ).isoformat()
    with sqlite3.connect(app.config['DATABASE']) as db:
        db.executemany("INSERT INTO packages(client_id,public_id,tracking,width,height,length,weight,category,base_price,status,created_at) VALUES(1,?,?,10,10,10,1,'Pequeno',4.9,'aguardando_aviso',?)",[(f'PCTPCA-{i}',f'TEST{i}',stamp) for i in range(28)])
    first=client.get('/painel/pacotes?status=unnotified&q=TEST').text
    assert first.count('<article class="package">')==25
    assert 'status=unnotified&amp;q=TEST&amp;page=2' in first
    last=client.get('/painel/pacotes?status=unnotified&q=TEST&page=2').text
    assert last.count('<article class="package">')==3
    assert 'Nenhum pacote encontrado.' in client.get('/painel/pacotes?status=picked').text
    assert client.get('/painel/pacotes?page=999').status_code==302
    with sqlite3.connect(app.config['DATABASE']) as db:
        assert db.execute('SELECT count(*) FROM packages').fetchone()[0]==28


def test_catalog_permission(setup):
    app,client=setup
    db=DatabaseConnection(app.config['DATABASE'])
    db.execute('UPDATE staff_users SET can_packages=0 WHERE id=1');db.commit();db.close()
    assert client.get('/painel/pacotes').status_code==403
    assert 'href="/painel/pacotes"' not in client.get('/painel').text
