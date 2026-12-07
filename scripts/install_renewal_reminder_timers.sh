#!/usr/bin/env bash
# Oracle: install scheduling only; retain production service/environment settings.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then echo 'Execute com sudo bash.'; exit 1; fi
production_checkout=/home/ubuntu/sistema-ponto-de-coleta-adelinha
test_checkout=/home/ubuntu/sistema-ponto-de-coleta-adelinha-teste
systemctl cat ponto-coleta-plan-reminders.service >/dev/null
for reminder_file in "$production_checkout/deployment/systemd/ponto-coleta-plan-reminders.timer" "$test_checkout/deployment/systemd/ponto-coleta-teste-plan-reminders.service" "$test_checkout/deployment/systemd/ponto-coleta-teste-plan-reminders.timer"; do
  test -f "$reminder_file"
done
install -m 644 "$production_checkout/deployment/systemd/ponto-coleta-plan-reminders.timer" /etc/systemd/system/
install -m 644 "$test_checkout/deployment/systemd/ponto-coleta-teste-plan-reminders.service" "$test_checkout/deployment/systemd/ponto-coleta-teste-plan-reminders.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now ponto-coleta-plan-reminders.timer ponto-coleta-teste-plan-reminders.timer
systemctl restart ponto-coleta-plan-reminders.timer ponto-coleta-teste-plan-reminders.timer
systemctl is-active ponto-coleta.service ponto-coleta-teste.service ponto-coleta-plan-reminders.timer ponto-coleta-teste-plan-reminders.timer
systemctl list-timers 'ponto-coleta*reminders*' --no-pager
