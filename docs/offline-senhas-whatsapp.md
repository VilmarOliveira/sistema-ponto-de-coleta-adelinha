# Senha local e lembrete manual por WhatsApp

## WhatsApp

Em Configurações → Plano → Ciclos e créditos, **Enviar por WhatsApp** abre
uma nova aba com o número cadastrado e o texto da renovação. O administrador
confere e envia pelo WhatsApp. Abrir o link não envia mensagens automaticamente.
O histórico registra **Mensagem aberta; envie pelo WhatsApp**, sem afirmar que
foi entregue. E-mail e avisos automáticos continuam independentes. O link
`/plano/assinar` exige login e encaminha ao plano da conta autenticada.

## Trocar senha local

No offline desbloqueado, abra **Backup e aparelho → Trocar senha local**.
Informe a senha atual, a nova senha (mínimo 8 caracteres) e a confirmação.
Funciona sem internet. Clientes, pacotes, retiradas, pendências e identificadores
são preservados. Cancelar, errar a senha ou falhar a gravação não substitui o cofre.
Uma aba desatualizada não pode sobrescrever os dados de outra aba.

## Preparar a recuperação por e-mail

Antes de esquecer a senha, conectado e com o cofre desbloqueado, abra
**Backup e aparelho → Habilitar recuperação por e-mail** e confirme a senha local.
É necessário entrar na Área do Ponto com a mesma conta individual que preparou
o aparelho, com permissões de clientes, pacotes e retiradas, e e-mail cadastrado.
Isso não envia registros locais ao servidor nem sincroniza pendências.
A tela informa quando a recuperação está habilitada.

Na tela bloqueada, **Esqueci minha senha** abre a recuperação: entre na Área do
Ponto na outra aba, solicite o código no e-mail desse operador e informe o código
e a nova senha duas vezes. Requer internet. O código vale 10 minutos, tem no máximo
5 tentativas e é consumido uma única vez. Cada operador pode solicitar até 3
códigos em 15 minutos, aguardando 1 minuto entre envios, mesmo em cofres diferentes.
As restrições de destinatários de testes continuam valendo.

Um cofre antigo sem recuperação habilitada precisa da senha atual para ativá-la.
A opção não recupera dados já criptografados se a senha foi esquecida antes da
ativação. Não remover dados do navegador com operações ainda não sincronizadas.
Cofres, recuperação e contas de testes/produção permanecem separados. Mudanças
no e-mail do operador exigem habilitar novamente usando a senha local.

## Compatibilidade e proteção

Cofres antigos v1 continuam abrindo e os backups anteriores continuam válidos
com sua senha original. Trocar a senha ou ativar a recuperação migra o cofre
local para v2 preservando seus registros. A senha antiga dos arquivos de backup
já baixados não muda; novos backups usam o novo envelope de senha.

V2 usa chave de dados AES-256-GCM aleatória, protegida pela senha via
PBKDF2-SHA256 (310.000 iterações), salt e IV novos. A recuperação guarda somente
uma cópia da chave de dados criptografada no servidor, vinculada à conta,
ambiente, origem e e-mail. Não guarda senha local nem registros do cofre.
A liberação exige sessão válida, permissões, CSRF e código por e-mail. A resposta
é `no-store`; dados de chave e códigos não entram no histórico operacional.
A recuperação depende da preservação do banco de recuperação e de SECRET_KEY;
a troca/perda de SECRET_KEY invalida a identificação já usada pelo offline.

## Instalação Oracle

Atualizar `develop` no checkout de testes e `main` no de produção. Em cada pasta,
executar `.venv/bin/pip install -r requirements.txt` **antes** de reiniciar o
serviço correspondente: a nova dependência é `cryptography`. A inicialização
cria duas tabelas de recuperação sem apagar registros existentes.

Reabrir o offline conectado para atualizar o cache (v12). Habilitar a recuperação
separadamente em cada ambiente/aparelho enquanto ainda souber a senha local.
Não é necessário preparar outro cofre nem apagar os dados locais.
