import asyncio
import hashlib
import hmac
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
import pytest
from backend.app import create_app, Settings
from backend.adapters import normalize_events
from backend.engine import new_conversation, respond

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT/'dist/config.json').read_text(encoding='utf-8'))
SCENARIOS = json.loads((ROOT/'tests/scenarios.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('scenario', SCENARIOS, ids=lambda s: s['name'])
def test_shared_contract(scenario):
    c = new_conversation('t', 'whatsapp')
    for text in scenario['inputs']:
        respond(c, text, CONFIG | scenario.get('config', {}))
    assert (c['status'], c['stage'], c['lead']) == (scenario['status'], scenario['stage'], scenario['lead'])


def wa(text='Quais são os preços?', mid='wamid.test', sender='user-test', account='wa-business-test'):
    return {'object':'whatsapp_business_account','entry':[{'id':'waba-test','changes':[{'field':'messages','value':{'metadata':{'phone_number_id':account},'messages':[{'from_user_id':sender,'id':mid,'type':'text','text':{'body':text}}]}}]}]}


def ig(text='Olá', mid='igmid.test'):
    return {'object':'instagram','entry':[{'id':'ig-business-test','messaging':[{'sender':{'id':'ig-user-test'},'recipient':{'id':'ig-business-test'},'message':{'mid':mid,'text':text}}]}]}


@pytest.fixture
def app(tmp_path):
    return create_app(Settings(app_secret='test-secret',verify_token='test-verify',admin_token='test-admin',db_path=str(tmp_path/'test.sqlite3'),whatsapp_accounts=('wa-business-test',),instagram_accounts=('ig-business-test',)))


def request(app, method, path, **kwargs):
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            return await client.request(method,path,**kwargs)
    return asyncio.run(run())


def post(app, payload, channel='whatsapp', signature=None):
    raw=json.dumps(payload,ensure_ascii=False).encode()
    sig=signature or 'sha256='+hmac.new(b'test-secret',raw,hashlib.sha256).hexdigest()
    return request(app,'POST','/webhooks/'+channel,content=raw,headers={'X-Hub-Signature-256':sig})


def admin(app, action, identifier, text=''):
    return request(app,'POST','/admin/actions',json={'conversation_id':identifier,'action':action,'text':text},headers={'Authorization':'Bearer test-admin'})


def test_verification_and_signature(app):
    good=request(app,'GET','/webhooks/whatsapp',params={'hub.mode':'subscribe','hub.verify_token':'test-verify','hub.challenge':'1234'})
    assert good.status_code==200 and good.text=='1234'
    assert request(app,'GET','/webhooks/instagram',params={'hub.mode':'subscribe','hub.verify_token':'wrong','hub.challenge':'123'}).status_code==403
    assert post(app,wa(),signature='sha256=wrong').status_code==403
    assert app.state.store.list()==[]
    assert request(app,'GET','/admin/conversations').status_code==401


def test_dedup_persistence_and_pause(app):
    assert post(app,wa('atendente')).json()['processed']==1
    assert post(app,wa('atendente')).json()['duplicates']==1
    c=app.state.store.list()[0]
    assert c['status']=='waiting' and len(c['messages'])==2
    assert post(app,wa('preço','wamid.2')).status_code==200
    assert len(app.state.store.list()[0]['messages'])==3
    assert admin(app,'takeover',c['id']).status_code==200
    assert admin(app,'reply',c['id'],'Vou ajudar.').json()['status']=='human'
    assert admin(app,'resume',c['id']).json()['status']=='bot'
    post(app,wa('preço','wamid.3'))
    c=app.state.store.list()[0]
    assert c['messages'][-1]['text']==CONFIG['pricing']
    # A fresh app over the same file retains dedup and state.
    db_path=app.state.store.path
    fresh=create_app(Settings(db_path=db_path))
    assert fresh.state.store.list()==[c]
    with fresh.state.store.connect() as db:
        assert db.execute('SELECT count(*) FROM outbox').fetchone()[0]==3
        assert db.execute("SELECT count(*) FROM outbox WHERE state!='simulated'").fetchone()[0]==0


def test_instagram_and_ignored_events(app):
    assert post(app,ig(),channel='instagram').json()['processed']==1
    payload=ig(mid='echo');payload['entry'][0]['messaging'][0]['message']['is_echo']=True
    assert post(app,payload,channel='instagram').json()['received']==0
    assert post(app,wa(account='unknown')).json()['received']==0
    status=wa();del status['entry'][0]['changes'][0]['value']['messages']
    assert post(app,status).json()['received']==0
    unsupported=ig(mid='photo');del unsupported['entry'][0]['messaging'][0]['message']['text']
    assert post(app,unsupported,channel='instagram').json()['received']==0
    assert post(app,ig()).status_code==400


def test_atomic_concurrency_and_account_scope(app):
    events=normalize_events('whatsapp',wa(),('wa-business-test',))
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(lambda _:app.state.store.process(events),range(8)))
    assert sum(results)==1
    assert len(app.state.store.list()[0]['messages'])==2
    other=normalize_events('whatsapp',wa(account='other'),('other',))
    assert app.state.store.process(other)==1
    assert len(app.state.store.list())==2


def test_invalid_body_limits_and_admin(app,tmp_path):
    assert post(app,{'object':'whatsapp_business_account','entry':None}).status_code==400
    assert post(app,wa('x'*2001)).status_code==400
    raw=b'{invalid';sig='sha256='+hmac.new(b'test-secret',raw,hashlib.sha256).hexdigest()
    assert request(app,'POST','/webhooks/whatsapp',content=raw,headers={'x-hub-signature-256':sig}).status_code==400
    assert request(app,'POST','/webhooks/whatsapp',content=b'x'*1_048_577).status_code==413
    assert admin(app,'reply','missing','hello').status_code==404
    post(app,wa())
    c=app.state.store.list()[0]
    assert admin(app,'reply',c['id'],'hello').status_code==409
    assert admin(app,'reply',c['id'],' ').status_code==422
    closed=create_app(Settings(db_path=str(tmp_path/'closed.sqlite3')))
    assert request(closed,'GET','/webhooks/whatsapp').status_code==503
    assert request(closed,'POST','/webhooks/whatsapp',json={}).status_code==503
    assert request(closed,'GET','/admin/conversations').status_code==503


def test_whatsapp_legacy_sender(app):
    payload=wa();msg=payload['entry'][0]['changes'][0]['value']['messages'][0]
    msg['from']=msg.pop('from_user_id')
    assert post(app,payload).json()['processed']==1


def test_disabled_qualification_cancels_inflight():
    c=new_conversation('t','instagram')
    for text in ['Quero agendar','Sim','Marina']:
        respond(c,text,CONFIG)
    respond(c,'Olá',CONFIG|{'qualificationEnabled':False})
    assert c['stage']=='idle' and c['lead']=={}
