# letshelp-dados

Causas da semana exibidas no site [letshelp.com.br](https://letshelp.com.br).

- `causes.json`: lista de vaquinhas ativas, com uma causa em destaque por categoria.
- Atualizado toda segunda-feira pela rotina semanal do Let's Help.
- O site lê este arquivo e, se o GitHub não responder, usa a cópia guardada na hospedagem.

## Páginas para o Google

A cada mudança no `causes.json`, a Action **Publicar páginas no site** roda `build/gerar_paginas.py` e envia por FTP:

- `categoria/<slug>.html`: cada categoria já com título, descrição, canonical, H1, cards e dados estruturados no HTML (o Google não precisa rodar o JavaScript para ver as causas);
- `sitemap.xml` com a data da atualização;
- `data/causes.json`: a cópia de reserva da hospedagem, sempre igual à do GitHub.

O modelo da página e a lista de categorias vêm do próprio site (`/categoria.html` e `main.js`). Se o modelo mudar a ponto de o script não achar um trecho, a Action falha e nada é publicado.

Segredos do repositório (Settings > Secrets and variables > Actions): `FTP_SERVER`, `FTP_USERNAME` e `FTP_PASSWORD`. A conta FTP deve ter como pasta inicial só a do site (`/letshelp.com.br`), porque a hospedagem guarda outros sites. Sem os segredos, a Action só gera as páginas e guarda na branch `paginas`.

No `.htaccess` da hospedagem, antes da regra que já manda `/categoria/...` para `categoria.html`:

```
RewriteCond %{DOCUMENT_ROOT}/categoria/$1.html -f
RewriteRule ^categoria/([a-z]+)/?$ /categoria/$1.html [L]
```

Teste local: `python3 build/gerar_paginas.py --modelo categoria.html --mainjs main.js --saida /tmp/dist`
