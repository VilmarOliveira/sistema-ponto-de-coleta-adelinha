# Abas de pacotes — avaliação em testes

Somente develop recebe esta alteração. A aba Visão geral conserva os formulários de entrada e retirada e os alertas atuais. Todos os pacotes abre /painel/pacotes, com busca por nome, CPF, rastreio e códigos de cliente/pacote, filtros e 25 resultados por página. Aguardando retirada inclui todos os pacotes com esse status, inclusive os vencidos; os três filtros de prazo mantêm os critérios do painel. As contagens respeitam a busca. Registros retirados mostram a data de retirada, sem apresentar um saldo atual como valor histórico pago.

Não altera dados, tabelas, credenciais ou pagamentos. Acesso exige a mesma permissão de consulta de pacotes. Nenhuma alteração deve ser promovida para main sem aprovação do usuário após avaliar o visual.

Para ativar: na pasta sistema-ponto-de-coleta-adelinha-teste, git pull --ff-only origin develop e sudo systemctl restart ponto-coleta-teste.service.

Para desfazer, reverta somente o merge desta PR (git revert -m 1 SHA_DO_MERGE), publique a reversão em develop e atualize/reinicie somente o serviço de testes. Evite reset --hard: a reversão preserva alterações posteriores e não apaga cadastros ou movimentações. Não há migração para desfazer.
