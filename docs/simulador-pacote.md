# Simulador público de pacote

Disponível na página inicial (`#simulador`) e diretamente em `/simulador-pacote`,
sem login. Solicita comprimento/largura/altura em cm e peso em kg, aceitando
vírgula ou ponto decimal. Exibe categoria e valor avulso ou explica a recusa.

A classificação usa `core.classify_package`, a mesma regra do recebimento:
Pequeno exige soma <=80 cm **e** peso <=10 kg; Grande aceita soma <=150 cm **e**
peso <=20 kg. Ultrapassar qualquer limite do Grande impede o recebimento.
Preços vêm das constantes operacionais de `core`, sem tabela duplicada no JS.
A entrada usa Decimal para respeitar limites exatos (incluindo decimais).

O simulador não salva cliente/pacote, não cria cobrança, não consulta saldo de
plano e não inclui atrasos. Orienta consultar a embalagem final com o vendedor;
a equipe confere a classificação no recebimento. Funciona também sem JS via
formulário GET; com JS atualiza o resultado sem recarregar e limpa a estimativa
ao editar ou limpar os campos. Requisições antigas não substituem o resultado
mais recente. Falhas de conexão exibem mensagem e permitem tentar novamente.

Instalação: atualizar main/develop nos respectivos checkouts Oracle e reiniciar
ponto-coleta.service/ponto-coleta-teste.service. Não há configuração nova de env
ou migração de dados. Recarregar a página após atualizar o cache público v51.
