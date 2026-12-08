export const normalize = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
export function newConversation(id, channel, name) {
  return {id,channel,name,status:'bot',stage:'idle',lead:{},messages:[],events:[],misses:0};
}
export function respond(c, input, cfg) {
  input=String(input).trim();
  if (!input) return null;
  const s = normalize(input);
  if (c.status !== 'bot') return null;
  if (!cfg.qualificationEnabled && !['idle','done'].includes(c.stage)) { c.stage='idle'; c.lead={}; }
  if (/\b(atendente|humano|pessoa|equipe)\b/.test(s)) {
    c.status='waiting'; c.stage='idle';
    return 'Encaminhei sua conversa para nossa equipe. O atendimento automático está pausado e uma pessoa poderá continuar com todo o histórico.';
  }
  if (/^(cancelar|sair|parar)$/.test(s)) {
    c.stage='idle'; c.lead={}; c.misses=0; return 'Tudo bem, cancelei a coleta e limpei os campos do pedido. As mensagens anteriores continuam no histórico local. Posso ajudar com uma dúvida?';
  }
  if (c.stage==='consent') {
    if (/^(sim|aceito|autorizo|concordo)$/.test(s)) {c.lead.consent=true;c.stage='name';c.misses=0;return 'Obrigada! Qual nome você quer usar no pedido?';}
    if (/^(nao|recuso|agora nao)$/.test(s)) {c.stage='idle';c.lead={};return 'Sem problema. Não vou registrar um pedido. Você ainda pode consultar preços e horários ou falar com a equipe.';}
    return 'Você autoriza registrar nome, serviço e preferência de período para a equipe responder a este pedido? Responda Sim ou Não. Use apenas dados fictícios nesta demonstração.';
  }
  if (c.stage==='name') {
    if (input.trim().length<2 || input.trim().length>80) return 'Informe um nome de 2 a 80 caracteres. Pode ser um nome fictício.';
    c.lead.name=input.trim();c.stage='service';return `Certo, ${c.lead.name}! Qual serviço você procura: ${cfg.services.join(', ')}?`;
  }
  if (c.stage==='service') {
    const service=cfg.services.find(x=>s.includes(normalize(x)));
    if (!service) return `Escolha um dos serviços: ${cfg.services.join(', ')}. Para outro serviço, escreva “atendente”.`;
    c.lead.service=service;c.stage='period';return 'Qual período prefere: manhã, tarde ou sem preferência? Isso registra uma preferência, ainda não é um agendamento.';
  }
  if (c.stage==='period') {
    const period=/manha/.test(s)?'Manhã':/tarde/.test(s)?'Tarde':/sem preferencia/.test(s)?'Sem preferência':null;
    if(!period)return 'Escolha manhã, tarde ou sem preferência.';
    c.lead.period=period;c.stage='done';c.status='waiting';
    return `Pedido registrado: ${c.lead.name}, ${c.lead.service}, ${period.toLowerCase()}. A equipe vai confirmar os detalhes nesta conversa. Nenhum horário foi reservado. O atendimento automático está pausado.`;
  }
  if (/orcamento|agendar|marcar|reserva/.test(s) && cfg.qualificationEnabled) {
    c.stage='consent';c.lead={};c.misses=0;return 'Posso registrar nome, serviço e preferência de período para a equipe responder a este pedido? Responda Sim ou Não. Use apenas dados fictícios nesta demonstração. Você pode cancelar a qualquer momento.';
  }
  if (cfg.faqEnabled) {
    if (/preco|valor|custa|tabela/.test(s)) {c.misses=0;return cfg.pricing;}
    if (/horario|funciona|abre|aberto/.test(s)) {c.misses=0;return cfg.hours;}
    if (/endereco|local|onde|fica/.test(s)) {c.misses=0;return cfg.address;}
    if (/servico|oferece/.test(s)) {c.misses=0;return `Nossos serviços são: ${cfg.services.join(', ')}. Quer solicitar um orçamento?`;}
  }
  if (/^(oi|ola|bom dia|boa tarde|boa noite|menu)[!?. ]*$/.test(s)) {c.misses=0;return cfg.welcome;}
  c.misses++;
  if(c.misses>=2){c.status='waiting';return 'Não encontrei essa informação na base. Encaminhei sua dúvida para a equipe e pausei as respostas automáticas.';}
  return 'Ainda não tenho essa informação na base. Posso ajudar com preços, horários ou orçamento. Se preferir, escreva “atendente”.';
}
export function suggestions(c) {
  if(c.status!=='bot')return ['Pode me ajudar com o pedido?'];
  return ({consent:['Sim','Não'],name:['Marina Costa'],service:['Corte','Coloração','Tratamento'],period:['Manhã','Tarde','Sem preferência']})[c.stage] || ['Quais são os preços?','Quero um orçamento','Qual o horário?','Falar com atendente'];
}
