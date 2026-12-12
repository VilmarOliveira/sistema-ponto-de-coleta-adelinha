# Listas dos cartões de atenção

Os três cartões do painel abrem `/painel/alertas/today`, `/late` e `/expired`,
com título e somente os pacotes da situação escolhida. Cada lista tem 25
pacotes por página, contador total e botão Voltar ao painel. Exibe código,
cliente, rastreio, categoria/soma das medidas/peso, prazo, atraso e valor,
com Ver pacote e o lembrete manual por WhatsApp já existente.

Contadores e páginas compartilham o mesmo cálculo por dia corrido em
America/Sao_Paulo: dia 4 = Vencem hoje; dias 5–10 = Atrasados; dia 11 em diante
= Prazo de 10 dias encerrado. Só entram pacotes aguardando retirada, com aviso
válido. Os dias do aviso e as regras de cobrança não são alterados.

A seleção não é mais truncada nos primeiros 200 registros. Os contadores
consideram todos os pacotes elegíveis; os valores são calculados apenas para
os 25 registros exibidos na página filtrada. O painel fica com os três cartões,
sem repetir as listas completas abaixo deles.

Exige login da equipe e permissão de pacotes, igual à consulta de detalhes.
Não há migração de dados ou configuração nova: atualizar main/develop e
reiniciar os serviços correspondentes na Oracle.
