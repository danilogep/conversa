import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from .engine import new_conversation, respond


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path, config):
        self.path, self.config = str(path), config
        with closing(self.connect()) as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS processed (channel TEXT, account TEXT, message_id TEXT,
                    PRIMARY KEY(channel, account, message_id));
                CREATE TABLE IF NOT EXISTS outbox (id INTEGER PRIMARY KEY, conversation_id TEXT,
                    role TEXT, body TEXT, created_at TEXT, state TEXT DEFAULT 'simulated');
            ''')

    def connect(self):
        return sqlite3.connect(self.path, timeout=15)

    def get(self, db, identifier):
        row = db.execute('SELECT data FROM conversations WHERE id=?', (identifier,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, db, c):
        db.execute('INSERT OR REPLACE INTO conversations VALUES (?,?)', (c['id'], json.dumps(c, ensure_ascii=False)))

    def add(self, db, c, role, text):
        c['messages'].append(dict(role=role, text=text, at=now()))
        if role != 'customer':
            db.execute('INSERT INTO outbox(conversation_id,role,body,created_at) VALUES(?,?,?,?)', (c['id'], role, text, now()))

    def process(self, events):
        processed = 0
        # One transaction per delivery: dedup, state, history and simulated outbox commit together.
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            for e in events:
                inserted = db.execute('INSERT OR IGNORE INTO processed VALUES (?,?,?)', (e.channel, e.account, e.message_id)).rowcount
                if not inserted:
                    continue
                c = self.get(db, e.conversation_id) or new_conversation(e.conversation_id, e.channel)
                self.add(db, c, 'customer', e.text)
                before = c['status']
                answer = respond(c, e.text, self.config)
                if answer:
                    self.add(db, c, 'bot', answer)
                if before != c['status']:
                    c['events'].append(dict(text='Transferência; bot pausado', at=now()))
                self.put(db, c)
                processed += 1
        return processed

    def list(self):
        with closing(self.connect()) as db:
            return [json.loads(row[0]) for row in db.execute('SELECT data FROM conversations ORDER BY rowid DESC')]

    def action(self, identifier, action, text=''):
        with closing(self.connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            c = self.get(db, identifier)
            if c is None:
                raise KeyError(identifier)
            if action == 'resume':
                c.update(status='bot', misses=0)
            elif action == 'takeover':
                c['status'] = 'human'
            elif action == 'reply':
                if c['status'] == 'bot':
                    raise ValueError('Assuma o atendimento antes de responder')
                c['status'] = 'human'
                self.add(db, c, 'agent', text)
            c['events'].append(dict(text={'resume': 'Automação retomada explicitamente', 'takeover': 'Atendimento assumido; bot pausado', 'reply': 'Resposta manual simulada'}[action], at=now()))
            self.put(db, c)
            return c
