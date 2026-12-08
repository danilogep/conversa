# Registro de validação

Data: 8 de dezembro de 2026.

## Ambiente

Windows/PowerShell; Node v25.2.1, Python 3.12.10. Execução com FastAPI 0.109.0 e httpx 0.28.1 já disponíveis no ambiente. Nenhum pacote global foi atualizado. O arquivo de requisitos informa faixas para instalação isolada; outras combinações dentro dessas faixas não foram verificadas.

## Verificações automatizadas executadas

- `node --check dist/app.js`: aprovado.
- `npm test`: 13 testes aprovados.
- `python -m pytest tests/test_backend.py -q`: 16 testes aprovados.
- API iniciada com uvicorn `--factory`; `/health` retornou `status=ok`, `outbound=simulation-only`, `frontend_connected=false`.

Cobertura de cenários: pedido completo, recusa, cancelamento, validação das etapas, transferência explícita, duas dúvidas não compreendidas, retomada da sequência de falhas após saudação, flags desativadas, conteúdo editado, pausa preservando estado e sugestões. No backend: GET de verificação, assinatura inválida, administração protegida, mensagens duplicadas, transação concorrente, isolamento entre contas, persistência após nova instância, resposta manual/retomada, ecos e mídias ignorados, BSUID e remetente legado, payload inválido e limites de tamanho.

## Revisão pelo navegador

Prévia servida por HTTP em `127.0.0.1:4173`. Foram executados na interface:

- Orçamento completo em WhatsApp e Instagram simulados, com dados refletidos no painel e indicadores.
- Assunção, resposta manual, mensagem do cliente enquanto pausado sem resposta do bot, retomada e nova resposta de FAQ.
- Edição de preços, salvamento, consulta retornando o texto alterado e persistência após recarregar.
- Filtro Instagram + busca por Beatriz retornando a conversa correspondente.
- Desativação da qualificação impedindo iniciar a coleta.
- Reinicialização pelo botão, restaurando a base e os dados iniciais.
- Roteiro abrindo modal e criando conversa no canal escolhido.
- Exportações JSON e CSV baixadas e abertas: cinco conversas no JSON e dois pedidos consentidos no CSV da sessão de teste.
- Layout desktop em 1440 px e celular em 390 px. A medição de largura no celular não indicou transbordamento horizontal da página. Capturas em `docs/images`.

Os testes não representam uma auditoria completa de acessibilidade nem homologação nos aplicativos WhatsApp/Instagram. O HTML inclui labels, navegação semântica, região de histórico e notificações; revisão com leitor de tela ainda não foi realizada. Falhas de armazenamento são tratadas no código, mas bloqueio de quota/permissão do navegador não foi induzido na revisão manual. Nenhum envio externo foi feito.

## Infraestrutura

A sessão antiga do helper não pôde ser retomada (`Unknown process id`). O helper foi aberto novamente com credencial renovada para o mesmo projeto e retornou o checkout existente. Isso resolveu a sincronização desta execução, mas não diagnostica a causa das reconexões anteriores. A situação efetiva da publicação está em `publicacao.md`.
