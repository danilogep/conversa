import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Header, Depends
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from .adapters import normalize_events
from .store import Store

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Settings:
    app_secret: str = ''
    verify_token: str = ''
    admin_token: str = ''
    db_path: str = str(ROOT / 'backend' / 'conversa.sqlite3')
    whatsapp_accounts: tuple = ()
    instagram_accounts: tuple = ()

    @classmethod
    def from_env(cls):
        return cls(app_secret=os.getenv('META_APP_SECRET', ''), verify_token=os.getenv('META_VERIFY_TOKEN', ''),
                   admin_token=os.getenv('CONVERSA_ADMIN_TOKEN', ''), db_path=os.getenv('CONVERSA_DB_PATH', cls.db_path),
                   whatsapp_accounts=tuple(x.strip() for x in os.getenv('WHATSAPP_PHONE_NUMBER_IDS', '').split(',') if x.strip()),
                   instagram_accounts=tuple(x.strip() for x in os.getenv('INSTAGRAM_ACCOUNT_IDS', '').split(',') if x.strip()))


class Action(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=4000)
    action: Literal['takeover', 'reply', 'resume']
    text: str = Field(default='', max_length=2000)


def create_app(settings=None):
    settings = settings or Settings.from_env()
    config = json.loads((ROOT / 'dist/config.json').read_text(encoding='utf-8'))
    app = FastAPI(title='Conversa · API local', version='1.0.0')
    store = Store(settings.db_path, config)
    app.state.store = store

    def admin(authorization: str = Header(default='')):
        if not settings.admin_token:
            raise HTTPException(503, 'Configure CONVERSA_ADMIN_TOKEN para habilitar a administração')
        if not hmac.compare_digest(authorization.encode(), ('Bearer ' + settings.admin_token).encode()):
            raise HTTPException(401, 'Credencial inválida')

    @app.get('/health')
    def health():
        return {'status': 'ok', 'outbound': 'simulation-only', 'frontend_connected': False}

    @app.get('/webhooks/{channel}', response_class=PlainTextResponse)
    def verify(channel: Literal['whatsapp', 'instagram'], request: Request):
        if not settings.verify_token:
            raise HTTPException(503, 'Webhook não configurado')
        q = request.query_params
        if q.get('hub.mode') != 'subscribe' or not hmac.compare_digest(q.get('hub.verify_token', '').encode(), settings.verify_token.encode()) or not q.get('hub.challenge'):
            raise HTTPException(403, 'Verificação inválida')
        return q['hub.challenge']

    @app.post('/webhooks/{channel}')
    async def webhook(channel: Literal['whatsapp', 'instagram'], request: Request):
        if not settings.app_secret:
            raise HTTPException(503, 'Assinatura não configurada')
        # Enforce an actual streaming bound, regardless of Content-Length.
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 1_048_576:
                raise HTTPException(413, 'Limite local de 1 MiB excedido')
        signature = request.headers.get('x-hub-signature-256', '')
        expected = 'sha256=' + hmac.new(settings.app_secret.encode(), raw, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature.encode(), expected.encode()):
            raise HTTPException(403, 'Assinatura inválida')
        try:
            payload = json.loads(raw)
            accounts = settings.whatsapp_accounts if channel == 'whatsapp' else settings.instagram_accounts
            events = normalize_events(channel, payload, accounts)
        except (ValueError, TypeError, AttributeError, KeyError):
            raise HTTPException(400, 'Payload inválido ou incompatível')
        processed = store.process(events)
        return {'received': len(events), 'processed': processed, 'duplicates': len(events)-processed, 'outbound': 'simulation-only'}

    @app.get('/admin/conversations', dependencies=[Depends(admin)])
    def conversations():
        return store.list()

    @app.post('/admin/actions', dependencies=[Depends(admin)])
    def action(body: Action):
        if body.action == 'reply' and not body.text.strip():
            raise HTTPException(422, 'Resposta vazia')
        try:
            return store.action(body.conversation_id, body.action, body.text.strip())
        except KeyError:
            raise HTTPException(404, 'Conversa não encontrada')
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    return app


# uvicorn backend.app:create_app --factory binds application creation to startup.
