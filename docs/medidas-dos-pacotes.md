# Medidas e peso vinculados ao pacote

A apresentação é única e usa soma, nunca volume:
`Pequeno — 30 + 30 + 20 = 80 cm — 10 kg`.
A ordem é comprimento + largura + altura, seguida do peso em kg.

O mesmo resumo acompanha o pacote em listas/alertas do ponto, cadastro/edição,
exclusão, ficha do cliente, área e histórico do cliente, seleção/resumo de
retirada, pagamento antecipado, detalhes e comprovantes HTML/PDF. A aplicação
offline também mostra o resumo nos registros, seleção, histórico e comprovante
local. Cada pacote de uma retirada mantém sua própria informação.

Novas retiradas, tanto online quanto importadas do offline, gravam as quatro
medidas em `pickup_packages`, dentro da mesma transação da retirada. Esses
snapshots não mudam se o cadastro do pacote for corrigido posteriormente.
A categoria e os valores financeiros existentes não são recalculados.

Nos registros antigos sem snapshot de medidas, exibem-se os valores disponíveis
no cadastro com a indicação `(medidas do cadastro)`. Não se afirma que esses
valores foram registrados no instante da retirada. Se não houver medidas/peso
persistidos, aparece `Medidas não registradas` / `Peso não registrado`, sem
inventar valores zero. Nenhuma medida histórica é preenchida em lote.

O histórico e comprovante do cliente continuam limitados aos próprios pacotes;
retiradas compartilhadas não revelam medidas/identificadores de outros clientes.

Na Oracle: atualizar cada checkout (`develop` para testes, `main` para produção)
e reiniciar seus serviços web. A inicialização adiciona quatro colunas opcionais
sem apagar dados. Não é necessário alterar o env. Reabrir páginas com Ctrl+F5 e
o offline conectado para atualizar os caches público v52 e offline v13.
