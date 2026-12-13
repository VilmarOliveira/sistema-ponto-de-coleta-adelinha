import hashlib,hmac,json
from app import create_app,qr_code_data_url
from fastflow_gateway import Settings


def config(tmp_path,**extra):
    return dict(TESTING=True,SITE_ENVIRONMENT='test',DATABASE=str(tmp_path/'realpix.db'),
        STAGING_FAST_PIX_ENABLED='1',STAGING_FAST_PIX_API_KEY='fake-staging-key',
        STAGING_FAST_PIX_WEBHOOK_SECRET='t'*40,**extra)


def test_opt_in_uses_only_staging_credentials_and_callback(tmp_path):
    app=create_app(config(tmp_path,FASTFLOW_API_KEY='fake-production-key',FASTFLOW_WEBHOOK_SECRET='p'*40,
        FASTFLOW_PUBLIC_ORIGIN='https://www.pontodecoletaadelinha.com'))
    with app.app_context():
        settings=Settings.from_config(app.config)
        assert settings.ready and settings.new_charges_enabled and not settings.card_enabled
        assert settings.api_key=='fake-staging-key' and settings.webhook_secret=='t'*40
        assert settings.callback('fixture')=='https://pontodecoletaadl.servehttp.com/webhooks/testes-fastflow/pedidos/fixture'
        assert qr_code_data_url('fake-pix-code') is not None
    assert 'Pix Fast real habilitado' in app.test_client().get('/').text
    # Opt-in alone must never fall back to generic production credentials.
    opts=config(tmp_path,FASTFLOW_API_KEY='fake-production-key',FASTFLOW_WEBHOOK_SECRET='p'*40)
    opts['STAGING_FAST_PIX_API_KEY']='';opts['STAGING_FAST_PIX_WEBHOOK_SECRET']=''
    assert not Settings.from_config(opts).ready


def test_staging_signed_callback_authentication(tmp_path):
    app=create_app(config(tmp_path));client=app.test_client()
    body=json.dumps({'test':True}).encode()
    signature='sha256='+hmac.new(('t'*40).encode(),body,hashlib.sha256).hexdigest()
    assert client.post('/webhooks/testes-fastflow',data=body,headers={'X-Webhook-Signature':signature}).status_code==200
    for suffix in ('pedidos','retiradas'):
        url='/webhooks/testes-fastflow/'+suffix+'/fixture'
        assert client.post(url,data=body).status_code==401
        assert client.post(url,data=body,headers={'X-Webhook-Signature':signature}).status_code==200
    assert 'ponto_coleta_teste=' in client.get('/').headers.get('Set-Cookie','')


def test_real_pix_opt_in_allows_only_mocked_gateway_calls(tmp_path,monkeypatch):
    from fastflow_gateway import FastFlow
    app=create_app(config(tmp_path))
    calls=[]
    class Response:
        status_code=200
        def json(self):return {'success':True,'data':{'api_provider':'fastflow'}}
    def fake_request(method,url,**kwargs):
        calls.append((method,url,kwargs['headers']['Authorization']))
        return Response()
    monkeypatch.setattr('requests.request',fake_request)
    with app.app_context():
        assert FastFlow(Settings.from_config(app.config)).provider()
        app.config['FASTFLOW_ENABLED']='0'
        assert not Settings.from_config(app.config).ready
    assert len(calls)==1 and calls[0][2]=='Bearer fake-staging-key'
