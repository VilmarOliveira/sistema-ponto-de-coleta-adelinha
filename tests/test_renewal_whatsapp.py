from urllib.parse import urlparse,parse_qs
from test_plan import site, create_cycle
from test_app import login, token


def test_whatsapp_requires_admin_and_opens_composer_without_sending(site,monkeypatch):
    app,client,db,fake=site
    create_cycle(db,fake)
    cycle=db.execute('SELECT id FROM plan_cycles').fetchone()['id']
    path='/painel/plano/ciclos/'+cycle+'/aviso-whatsapp'
    import notifications
    monkeypatch.setattr(notifications,'send_email',lambda *a,**k:(_ for _ in ()).throw(AssertionError('WhatsApp does not send email')))
    response=client.post(path,data={'csrf_token':token(client)})
    assert response.status_code in (302,403) and 'wa.me' not in (response.location or '')
    login(client)
    assert client.post(path,data={}).status_code==400
    response=client.post(path,data={'csrf_token':token(client)})
    url=urlparse(response.location)
    assert url.netloc=='wa.me' and url.path=='/5516999999999'
    text=parse_qs(url.query)['text'][0]
    assert '/plano/assinar' in text and 'Entre na sua conta' in text
    assert db.execute('SELECT state FROM plan_reminders').fetchone()['state']=='whatsapp_opened'
    page=client.get('/painel/configuracoes/plano')
    assert 'Mensagem aberta; envie pelo WhatsApp' in page.text
