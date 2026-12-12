from decimal import Decimal
import pytest
from app import create_app
from package_simulator import estimate
import core


@pytest.mark.parametrize('dimensions,weight,category',[
    (('30','30','20'),'10','Pequeno'),
    (('30','30','20'),'10,01','Grande'),
    (('30','30','20,01'),'10','Grande'),
    (('60','50','40'),'20','Grande'),
    (('0,1','0,2','79,7'),'10','Pequeno'),
    (('60','50','40,01'),'20',None),
    (('10','10','10'),'20,01',None),
])
def test_simulator_matches_operational_boundaries(dimensions,weight,category):
    values=dict(zip(('length','width','height'),dimensions),weight=weight)
    result=estimate(values)
    if category:
        assert result['status']=='accepted' and result['category']==category
        _,price=core.classify_package(*(Decimal(values[k].replace(',','.')) for k in ('width','height','length','weight')))
        assert result['price']==price
    else:assert result['status']=='declined' and 'não pode ser recebido' in result['message']


@pytest.mark.parametrize('bad',['','0','-1','NaN','inf','1e6','1,2.3','<script>','9'*21])
def test_simulator_rejects_invalid_numbers(bad):
    with pytest.raises(ValueError):estimate(dict(length='30',width='30',height='20',weight=bad))


def test_public_simulator_uses_current_price_and_has_no_business_writes(tmp_path,monkeypatch):
    from database import DatabaseConnection
    app=create_app({'TESTING':True,'SECRET_KEY':'simulator-fixture','DATABASE':str(tmp_path/'simulator.db')})
    client=app.test_client()
    home=client.get('/')
    assert home.status_code==200 and 'Simulador de pacote' in home.text
    assert 'data-package-simulator' in home.text and 'pacote embalado' in home.text
    query={'length':'30','width':'30','height':'20','weight':'10'}
    monkeypatch.setattr(core,'SMALL_PACKAGE_PRICE',5.25)
    response=client.get('/simulador-pacote',query_string=query,headers={'Accept':'application/json'})
    assert response.status_code==200 and response.json['price']==5.25
    assert 'R$ 5,25' in response.json['message']
    html=client.get('/simulador-pacote',query_string=query)
    assert html.status_code==200 and 'R$ 5,25' in html.text and 'value="30"' in html.text
    invalid=client.get('/simulador-pacote',query_string={**query,'weight':'NaN'},headers={'Accept':'application/json'})
    assert invalid.status_code==400 and invalid.json['status']=='invalid'
    db=DatabaseConnection(app.config['DATABASE'])
    for table in ('clients','packages','pickups'):
        assert db.execute('SELECT COUNT(*) AS n FROM '+table).fetchone()['n']==0
    db.close()
