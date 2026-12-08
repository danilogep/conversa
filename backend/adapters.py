"""Somente mensagens de texto recebidas; não implementa Graph API de saída."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Incoming:
    channel: str
    account: str
    sender: str
    message_id: str
    text: str

    @property
    def conversation_id(self):
        # JSON avoids delimiter collisions between provider identifiers.
        import json
        return json.dumps([self.channel, self.account, self.sender], separators=(',', ':'))


def normalize_events(channel, payload, allowed_accounts):
    expected = 'whatsapp_business_account' if channel == 'whatsapp' else 'instagram'
    if not isinstance(payload, dict) or payload.get('object') != expected:
        raise ValueError('Objeto de webhook incompatível com o canal')
    events = []
    for entry in payload.get('entry', []):
        if channel == 'whatsapp':
            for change in entry.get('changes', []):
                if change.get('field') != 'messages':
                    continue
                value = change.get('value', {})
                account = value.get('metadata', {}).get('phone_number_id')
                if account not in allowed_accounts:
                    continue
                for msg in value.get('messages', []):
                    sender = msg.get('from_user_id') or msg.get('from')
                    body = msg.get('text', {}).get('body')
                    if msg.get('type') == 'text' and sender and msg.get('id') and isinstance(body, str):
                        events.append(Incoming(channel, account, sender, msg['id'], body))
        else:
            account = entry.get('id')
            if account not in allowed_accounts:
                continue
            for item in entry.get('messaging', []):
                msg = item.get('message', {})
                sender = item.get('sender', {}).get('id')
                if item.get('recipient', {}).get('id') != account or sender == account:
                    continue
                if any(msg.get(k) for k in ('is_echo', 'is_deleted', 'is_unsupported', 'is_self')):
                    continue
                body = msg.get('text')
                if sender and msg.get('mid') and isinstance(body, str):
                    events.append(Incoming(channel, account, sender, msg['mid'], body))
    if any(not isinstance(x, str) or len(x) > 1000 for e in events for x in (e.account, e.sender, e.message_id)):
        raise ValueError('Identificador inválido')
    if any(len(e.text) > 2000 for e in events):
        raise ValueError('Mensagem excede 2000 caracteres nesta base local')
    return events
