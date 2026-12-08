# Pesquisa dos adaptadores Meta

Consulta realizada em 8 de dezembro de 2026. As referências abaixo são oficiais. A implementação foi validada com payloads fictícios e não com contas reais.

## Referências verificadas

- [WhatsApp: visão geral e exemplo de notificação](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview/). O exemplo usa `object=whatsapp_business_account`, `entry[].changes[]`, `field=messages`, `value.metadata.phone_number_id` e `value.messages[]`. A documentação atual descreve `from_user_id` para BSUID e informa que `from` pode ser omitido para usuários com username. O parser prioriza BSUID e mantém fallback para o campo legado. Uma migração de identificadores já persistidos ainda exige estratégia própria de reconciliação.
- [WhatsApp: criação do endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint). Verificação GET por token/challenge, POST com `X-Hub-Signature-256`, HMAC-SHA256 calculado sobre o corpo original, HTTPS com certificado válido e reentregas que exigem deduplicação.
- [Meta: configuração de webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/). Contrato comum de verificação e autenticação dos eventos. O token de verificação e o app secret têm funções diferentes; um não substitui o outro.
- [Instagram: visão geral](https://developers.facebook.com/documentation/instagram-platform/webhooks). Conta profissional, configuração de callback, inscrição dos campos e ativação por conta. Login e permissões variam entre Instagram Login, Facebook Login e Unified Login; não são intercambiáveis.
- [Instagram: exemplos de notificações](https://developers.facebook.com/documentation/instagram-platform/webhooks/examples). Recepção textual em `object=instagram`, `entry[].messaging[]`, sender, recipient e `message.mid/text`; flags `is_echo`, `is_self`, `is_deleted` e `is_unsupported`. O parser não transforma notificações administrativas sem `mid/text` em mensagens do cliente.

## Decisões implementadas

1. Autenticar o corpo bruto antes de analisar JSON. Comparar assinatura e tokens com `hmac.compare_digest`.
2. Aceitar somente contas receptoras explicitamente configuradas no ambiente.
3. Deduplicar por canal + conta + ID da mensagem. Usar conta + remetente na chave de conversa.
4. Preservar histórico mesmo com bot pausado. Somente uma ação administrativa explícita permite retomar o bot.
5. Registrar respostas em outbox **simulada**, na mesma transação da mensagem. Nenhum cliente HTTP de saída faz parte do aplicativo.
6. Ignorar tipos que não são texto recebido suportado, sem prometer cobertura completa da plataforma.

## Pendências para integração real

Selecionar o modelo de login do Instagram, cadastrar o app/contas, obter permissões e revisão exigidas para o caso de uso, configurar HTTPS e inscrições, validar com eventos de contas reais, tratar migração de identidades, notificações de controle de conversa, anexos e políticas de envio aplicáveis. Implementar fila/outbox de entrega, tentativas, controle de autorização e monitoramento antes de uso em produção. Nenhum desses passos foi realizado na conta do usuário nesta tarefa.
