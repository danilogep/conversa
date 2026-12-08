# Conversa · Atendimento que continua

Demonstração independente de chatbot e automação de atendimento para portfólio. O Studio Aurora é um estúdio de beleza **fictício**. Os canais WhatsApp e Instagram da interface são **simulados**; não há conexão com contas reais, IA generativa ou agendamento efetivo.

![Caixa de atendimento do Conversa](docs/images/01-atendimento-desktop.jpg)

Da dúvida frequente ao pedido organizado: teste a coleta com consentimento, assuma o atendimento e acompanhe a pausa efetiva do bot. [Roteiro de um minuto](docs/roteiro-demo.md) · [Capturas dos fluxos](docs/images) · [Validação executada](docs/validacao.md).

## Executar a demonstração

Requer Node.js para os testes e Python 3.12 para servir os arquivos. O frontend não tem dependências npm.

```powershell
Set-Location D:/Documents/FREELANCER/06-Portfolio/conversa
npm run preview
```

Abra http://127.0.0.1:4173. Sirva por HTTP; abrir index.html por `file://` não suporta o carregamento do módulo e do JSON. Para encerrar o servidor, use Ctrl+C.

## O que está implementado

- Caixa com conversas fictícias dos dois canais, busca em nomes/mensagens e filtros por canal/status.
- Histórico, simulação de mensagens, sugestões executáveis e painel com etapa e dados coletados.
- FAQ por regras, orçamento com consentimento, nome, serviço e preferência de período; recusa e cancelamento.
- Transferência a pedido, após duas mensagens não compreendidas ou ao concluir a coleta.
- Pausa efetiva do bot, resposta manual e retomada explícita. Para retomar uma conversa aguardando equipe, primeiro assuma o atendimento.
- Indicadores derivados das conversas da sessão: total, automáticas, com equipe e pedidos com período informado. São contagens demonstrativas, não resultados comerciais.
- Base de respostas editável, ativação/desativação de FAQ e qualificação, persistência local com recuperação de falhas, reinicialização e exportações JSON/CSV.
- Roteiro interativo nos dois canais e layout adaptável a desktop e celular.
- Backend local FastAPI com SQLite, normalização de texto recebido, verificação GET, assinatura HMAC-SHA256, deduplicação transacional e administração autenticada.

## Executar a API local

Use um ambiente virtual para isolar dependências:

```powershell
Set-Location D:/Documents/FREELANCER/06-Portfolio/conversa
python -m venv .venv
.venv/Scripts/python -m pip install -r backend/requirements.txt
$env:META_APP_SECRET='segredo-local-ficticio'
$env:META_VERIFY_TOKEN='verificacao-local-ficticia'
$env:CONVERSA_ADMIN_TOKEN='administracao-local-ficticia'
$env:WHATSAPP_PHONE_NUMBER_IDS='wa-business-test'
$env:INSTAGRAM_ACCOUNT_IDS='ig-business-test'
.venv/Scripts/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8000
```

Os valores acima são exemplos fictícios para testes locais. Não use como credenciais reais. `backend/.env.example` documenta as variáveis; a aplicação lê o ambiente do processo e **não carrega esse arquivo automaticamente**. `CONVERSA_DB_PATH` permite escolher outro arquivo SQLite. A pasta de destino precisa existir.

Consulte http://127.0.0.1:8000/docs para o contrato OpenAPI e http://127.0.0.1:8000/health para diagnóstico. Sem segredos configurados, os webhooks/administração falham fechados com 503. Sem IDs de conta permitidos, nenhum evento de conta é processado. Não existe transporte de saída nem envio à Graph API. Cada resposta fica no histórico e na tabela `outbox` com estado `simulated`.

### Endpoints

| Método e caminho | Comportamento |
| --- | --- |
| GET `/health` | Diagnóstico sem dados de conversas |
| GET `/webhooks/whatsapp` ou `/webhooks/instagram` | Valida `hub.mode=subscribe`, `hub.verify_token`, devolve `hub.challenge` em texto |
| POST nos mesmos caminhos | Verifica `X-Hub-Signature-256` sobre os bytes originais, normaliza e persiste |
| GET `/admin/conversations` | Histórico local; exige `Authorization: Bearer <CONVERSA_ADMIN_TOKEN>` |
| POST `/admin/actions` | JSON com `conversation_id`, `action` (`takeover`, `reply`, `resume`) e `text` para resposta manual; mesmo Bearer |

O ID de conversa retornado pela API identifica canal, conta receptora e remetente. Passe-o exatamente como retornado. Resposta manual exige pausa/assunção prévia e texto não vazio. Todos os eventos de uma entrega, suas chaves de deduplicação, alterações de estado e respostas simuladas são gravados na mesma transação. Uma entrega repetida não adiciona mensagens nem respostas. Contas distintas não compartilham conversas.

## Arquitetura e limites

```text
Demo publicada ou local
  index.html + styles.css + app.js
    engine.js + config.json
    localStorage / downloads JSON e CSV

API local independente
  evento fictício assinado → adapters.py → engine.py
    SQLite: conversas + deduplicação + outbox simulada
    ações autenticadas: assumir / responder / retomar
```

**A demo estática não chama a API Python.** Edições na interface ficam somente no navegador; o backend carrega `dist/config.json` ao iniciar. Há dois motores determinísticos, em JS e Python, com cenários compartilhados para verificar o mesmo estado final; as frases podem variar. Não há LLM, treinamento de modelo, conexão homologada com a Meta, webhook público operacional ou reserva de agenda.

O adaptador WhatsApp cobre `entry[].changes[].value.messages[]` de tipo texto e prioriza `from_user_id` (BSUID), com fallback para `from`. O Instagram cobre `object=instagram`, `entry[].messaging[].message` textual recebido e ignora ecos, testes de autoenvio, exclusões e mídias não suportadas. Não cobre todas as variantes de login, `object=page`, anexos, postbacks, status de entrega, edições ou notificações de controle de conversa da Meta. Essas notificações não são equivalentes à pausa local do bot. Veja [a pesquisa e os limites dos adaptadores](docs/meta-webhooks.md).

O backend é uma base executável para evolução. Faltam validação com contas reais, escolhas de login/permissões e App Review aplicáveis, HTTPS, autorização por usuários/organização, retenção e exclusão de dados, fila de trabalho, observabilidade, limites de tráfego e integração de saída com controle das janelas/políticas de mensagens. A execução local é síncrona e usa um arquivo SQLite; o limite de corpo é 1 MiB e o texto é limitado a 2.000 caracteres, limites próprios desta base. Não exponha esta base como serviço pronto para produção.

## Dados e privacidade da demonstração

Use somente nomes e informações fictícias. O consentimento habilita o preenchimento de campos estruturados. Recusar não cria pedido; cancelar limpa esses campos, **sem apagar mensagens anteriores**. Reiniciar restaura as conversas e configurações da demo neste navegador. Isso não remove arquivos já exportados. O backend tem armazenamento separado e não é reiniciado por esse botão. O armazenamento local não é criptografado e não sincroniza entre dispositivos.

## Testes e validação

```powershell
Set-Location D:/Documents/FREELANCER/06-Portfolio/conversa
npm test
python -m pytest tests/test_backend.py -q
```

Os testes da API usam `httpx.ASGITransport`, banco temporário e payloads fictícios; nenhuma chamada à Meta. A matriz compartilhada está em `tests/scenarios.json`. Veja [o registro de validação](docs/validacao.md) para os resultados executados e limites da revisão visual.

## Materiais de portfólio

- [Textos para 99Freelas e Workana](docs/portfolio.md)
- [Roteiro de aproximadamente um minuto](docs/roteiro-demo.md)
- [Capturas reais da interface](docs/images)
- [Situação da publicação](docs/publicacao.md)

O projeto Sites existente é `appgprj_6b11847aa8a88191b10a1fcb8ee153a5`. A demo foi publicada com sucesso, mantendo a audiência privada; publicação não implica acesso de contratantes. Após autorização explícita do usuário, fichas do Conversa foram cadastradas no 99Freelas e na Workana em 08/12/2026, com capturas reais e sem link privado. Veja [o registro dos cadastros](docs/cadastros-portfolio.md).
