"""Motor determinístico Python. Contratos comuns ao motor estático são testados."""
import re
import unicodedata


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFD', str(text)) if unicodedata.category(c) != 'Mn').lower().strip()


def new_conversation(identifier, channel, name='Visitante'):
    return dict(id=identifier, channel=channel, name=name, status='bot', stage='idle', lead={}, messages=[], events=[], misses=0)


def respond(c, text, cfg):
    text = str(text).strip()
    if not text or c['status'] != 'bot':
        return None
    s = normalize(text)
    if not cfg['qualificationEnabled'] and c['stage'] not in ('idle', 'done'):
        c.update(stage='idle', lead={})
    if re.search(r'\b(atendente|humano|pessoa|equipe)\b', s):
        c.update(status='waiting', stage='idle')
        return 'Encaminhei sua conversa para a equipe. O atendimento automático está pausado.'
    if s in ('cancelar', 'sair', 'parar'):
        c.update(stage='idle', lead={}, misses=0)
        return 'Coleta cancelada e campos do pedido limpos. As mensagens continuam no histórico local.'
    if c['stage'] == 'consent':
        if s in ('sim', 'aceito', 'autorizo', 'concordo'):
            c['lead']['consent'] = True
            c.update(stage='name', misses=0)
            return 'Obrigada! Qual nome você quer usar no pedido?'
        if s in ('nao', 'recuso', 'agora nao'):
            c.update(stage='idle', lead={})
            return 'Sem problema. Não vou registrar um pedido. Você pode consultar preços e horários ou falar com a equipe.'
        return 'Autoriza registrar nome, serviço e preferência de período? Responda Sim ou Não. Use dados fictícios.'
    if c['stage'] == 'name':
        if not 2 <= len(text) <= 80:
            return 'Informe um nome de 2 a 80 caracteres. Pode ser fictício.'
        c['lead']['name'] = text
        c['stage'] = 'service'
        return f"Certo, {text}! Qual serviço procura: {', '.join(cfg['services'])}?"
    if c['stage'] == 'service':
        service = next((v for v in cfg['services'] if normalize(v) in s), None)
        if not service:
            return f"Escolha um dos serviços: {', '.join(cfg['services'])}. Ou escreva atendente."
        c['lead']['service'] = service
        c['stage'] = 'period'
        return 'Qual período prefere: manhã, tarde ou sem preferência? Ainda não é um agendamento.'
    if c['stage'] == 'period':
        period = 'Manhã' if 'manha' in s else 'Tarde' if 'tarde' in s else 'Sem preferência' if 'sem preferencia' in s else None
        if not period:
            return 'Escolha manhã, tarde ou sem preferência.'
        c['lead']['period'] = period
        c.update(stage='done', status='waiting')
        return f"Pedido registrado: {c['lead']['name']}, {c['lead']['service']}, {period.lower()}. A equipe confirmará os detalhes. Nenhum horário foi reservado. Automação pausada."
    if re.search('orcamento|agendar|marcar|reserva', s) and cfg['qualificationEnabled']:
        c.update(stage='consent', lead={}, misses=0)
        return 'Posso registrar nome, serviço e preferência de período? Responda Sim ou Não. Use dados fictícios. Você pode cancelar.'
    if cfg['faqEnabled']:
        for pattern, key in [('preco|valor|custa|tabela', 'pricing'), ('horario|funciona|abre|aberto', 'hours'), ('endereco|local|onde|fica', 'address')]:
            if re.search(pattern, s):
                c['misses'] = 0
                return cfg[key]
        if re.search('servico|oferece', s):
            c['misses'] = 0
            return f"Nossos serviços são: {', '.join(cfg['services'])}. Quer solicitar um orçamento?"
    if re.fullmatch(r'(oi|ola|bom dia|boa tarde|boa noite|menu)[!?. ]*', s):
        c['misses'] = 0
        return cfg['welcome']
    c['misses'] += 1
    if c['misses'] >= 2:
        c['status'] = 'waiting'
        return 'Não encontrei essa informação. Encaminhei para a equipe e pausei a automação.'
    return 'Ainda não tenho essa informação. Posso ajudar com preços, horários ou orçamento. Ou escreva atendente.'
