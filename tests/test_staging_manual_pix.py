from test_offline import setup
from test_app import token
from database import DatabaseConnection


def test_staging_manual_pix_requires_opt_in_and_returns_both_payload_and_qr(setup,monkeypatch):
    app,client=setup
    app.config['SITE_ENVIRONMENT']='test'
    monkeypatch.delenv('STAGING_MANUAL_PIX_ENABLED',raising=False)
    db=DatabaseConnection(app.config['DATABASE'])
    db.execute("UPDATE settings SET pix_key='00000000000000',pix_receiver_name='RECEBEDOR TESTE',pix_key_type='CNPJ' WHERE id=1");db.commit()
    body={'package_ids':'1','payment_method':'Pix AI','csrf_token':token(client)}
    response=client.post('/painel/retirada/resumo',data=body)
    assert response.status_code==200
    assert response.json['pix_configured'] is False
    assert response.json['pix_code'] is None and response.json['qr_code'] is None
    assert 'desativado no ambiente de testes' in response.json['pix_message']
    app.config['STAGING_MANUAL_PIX_ENABLED']='1'
    response=client.post('/painel/retirada/resumo',data=body)
    assert response.status_code==200 and response.json['pix_configured'] is True
    assert '54044.90' in response.json['pix_code']
    assert response.json['qr_code'].startswith('data:image/png;base64,')
    with app.app_context():
        from payment_policies import local_code
        assert local_code(db,'Pix AI',490) is None
        from app import qr_code_data_url
        assert qr_code_data_url('provider-fixture') is None
        assert qr_code_data_url(response.json['pix_code'],manual=True).startswith('data:image/png;base64,')
        from fastflow_gateway import Settings
        assert Settings.from_config(app.config).ready is False
    db.close()
