# Cadastro e avisos de renovação

Nomes novos e editados ficam em MAIÚSCULAS. Endereços usam iniciais maiúsculas,
com de/da/do/das/dos/e em minúsculas; UF e siglas conhecidas são preservadas.
E-mails ficam em minúsculas; observações usam maiúscula no início das frases.
CPF, CEP, telefone, rastreio, senhas, assinatura e textos de contratos não são
reescritos. Registros históricos não passam por alteração em lote.
A correção ocorre ao sair do campo, no envio e no servidor, também no offline.

O job de renovação deve rodar a cada 15 minutos. Envia uma vez por ciclo em
cada janela: até 48 horas antes (mais de 24h restantes) e até 24 horas antes
(ainda não vencido). Em condições normais chega perto de 48h/24h; após uma
indisponibilidade envia apenas o aviso da janela atual. Não envia depois do
vencimento. Renovação paga antecipadamente suprime os avisos do ciclo anterior.
Entregas não confirmadas ficam registradas e não são repetidas automaticamente.

O botão **Enviar aviso de renovação** está em Configurações → Plano → Ciclos e
créditos. Exige administrador e e-mail válido, bloqueia reenvios manuais por
10 minutos e registra data, resultado e autoria. Pode enviar para plano já
vencido, desde que ainda não renovado. O histórico de lembretes mostra todos
os envios; `delivery_uncertain` significa envio não confirmado.

O e-mail usa SITE_PUBLIC_ORIGIN do próprio ambiente e aponta a /plano/assinar.
O login é obrigatório e só abre o plano do usuário autenticado. Um link
encaminhado não permite acessar outra conta. Abrir o link não cria cobrança:
o cliente confere o plano/regras e gera Pix Fast na tela existente. A confirmação
de pagamento mantém o fluxo atual e os dias restantes da renovação antecipada.
As restrições de destinatários e de pagamento do ambiente de testes permanecem.

## Oracle

Após atualizar `main` e `develop` e reiniciar os dois serviços web, instalar
somente os timers e o job de testes abaixo. A configuração existente do serviço
de lembretes de produção é preservada (pasta, usuário e env próprios).

```bash
cd /home/ubuntu/sistema-ponto-de-coleta-adelinha &&
sudo install -m 644 deployment/systemd/ponto-coleta-plan-reminders.timer /etc/systemd/system/ &&
cd /home/ubuntu/sistema-ponto-de-coleta-adelinha-teste &&
sudo install -m 644 deployment/systemd/ponto-coleta-teste-plan-reminders.service deployment/systemd/ponto-coleta-teste-plan-reminders.timer /etc/systemd/system/ &&
sudo systemctl daemon-reload &&
sudo systemctl enable --now ponto-coleta-teste-plan-reminders.timer &&
sudo systemctl restart ponto-coleta-plan-reminders.timer ponto-coleta-teste-plan-reminders.timer &&
sudo systemctl list-timers 'ponto-coleta*reminders*' --no-pager
```

Se houver um drop-in antigo que define `OnCalendar`, ajustar esse drop-in:
`systemctl cat ponto-coleta-plan-reminders.timer --no-pager` deve mostrar apenas
o intervalo desejado. Primeiro testar usando apenas destinatários autorizados
no env de testes. O botão manual permite conferir o e-mail sem aguardar a janela.
Para o offline, reabrir conectado após atualizar e manter o mesmo cofre local.

Para instalar esse agendamento com um único comando, após atualizar ambos os checkouts:
`sudo bash scripts/install_renewal_reminder_timers.sh`.
