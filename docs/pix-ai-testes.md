# Pix AI manual na retirada de testes

O ambiente de testes bloqueava o payload e o QR, mas informava `pix_configured=true`
quando havia titular/CNPJ configurados. Isso exibia imagem quebrada e campo vazio.
Agora só há disponibilidade com payload e imagem válidos. Na ausência deles,
a tela limpa o QR/código anterior, bloqueia a confirmação e explica o motivo.

Para habilitar o Pix AI manual na retirada, configurar **somente** em
`/etc/ponto-coleta/site-teste.env`:

```dotenv
STAGING_MANUAL_PIX_ENABLED=1
```

Manter `SITE_ENVIRONMENT=test` e a chave CNPJ/titular próprios do ambiente.
Atualizar `develop`, instalar requirements se necessário e reiniciar
`ponto-coleta-teste.service`. Recarregar a página (Ctrl+F5).

A opção permite somente a geração local do código e QR da retirada; a conferência
continua manual no banco. Não habilita a API FastFlow ou QR de cobranças Fast,
nem modifica o fluxo de planos. O Pix do offline mantém sua opção separada,
`STAGING_OFFLINE_PIX_ENABLED`. Sem opt-in, a tela explica que o Pix está desativado.
