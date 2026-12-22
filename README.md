# Site Copetro

Site institucional da **COPETRO, Cooperativa de Economia e Crédito Mútuo dos Petroleiros no Estado de Minas Gerais**, com foco em empréstimo.

Flask + Jinja + CSS e JavaScript puros. Inclui painel de publicação de conteúdos, SEO/GEO, LGPD, acessibilidade auditada e deploy na KingHost (Python ou estático) ou por Docker (EasyPanel).

## Sumário

1. [Rodando localmente](#rodando-localmente)
2. [Deploy no EasyPanel](#deploy-no-easypanel)
3. [Deploy na KingHost](#deploy-na-kinghost)
4. [Variáveis de ambiente](#variáveis-de-ambiente)
5. [Painel de publicação](#painel-de-publicação)
6. [Estrutura](#estrutura)
7. [Rotas](#rotas)
8. [Conteúdo e dados](#conteúdo-e-dados)
9. [Formulários e WhatsApp](#formulários-e-whatsapp)
10. [SEO e GEO](#seo-e-geo)
11. [LGPD](#lgpd)
12. [Segurança](#segurança)
13. [Acessibilidade e auditorias](#acessibilidade-e-auditorias)
14. [Performance](#performance)
15. [Convenções de design](#convenções-de-design)
16. [Pendências](#pendências)

---

## Rodando localmente

Com Docker:

```bash
docker compose up --build      # http://localhost:6000
```

O compose monta o volume `copetro-data` em `/data` (posts e imagens do painel). Para testar o painel, crie um `.env` a partir de `.env.example` e defina `ADMIN_PASSWORD`.

Sem Docker:

```bash
pip install -r requirements.txt

# PowerShell
$env:ADMIN_PASSWORD="uma-senha"; $env:COOKIE_SECURE="0"; python app.py
# Linux/macOS
ADMIN_PASSWORD=uma-senha COOKIE_SECURE=0 python app.py
```

`COOKIE_SECURE=0` só é necessário em `http://` local. Sem `DATA_DIR`, os dados ficam em `./data/`.

**Ao subir um servidor de teste, mate antes qualquer processo na porta.** No Windows dois processos podem ocupar a mesma porta e o antigo continua respondendo com código velho.

---

## Deploy no EasyPanel

> **O `docker build` não foi executado no ambiente de desenvolvimento** (sem Docker instalado). O Dockerfile, o entrypoint e o gunicorn tiveram a lógica testada por partes, mas o primeiro build real acontece no EasyPanel. Se falhar, o log do build indica a linha.

1. **Repositório.** O EasyPanel constrói a partir do GitHub: `gabriellasaro-ui/site---copetro`, branch `main`.
2. **App.** *Project → Create → App*.
3. **Source.** GitHub, escolha repositório e branch. **Build: Dockerfile** (caminho `Dockerfile`).
4. **Environment.** Cole as variáveis da seção abaixo. Obrigatórias: `SITE_URL`, `ADMIN_PASSWORD_HASH` (ou `ADMIN_PASSWORD`), `SECRET_KEY`.
5. **Mounts (obrigatório).** Volume com caminho **`/data`**. Sem ele, cada deploy apaga o que a equipe publicou.
6. **Domains.** `copetro.org.br` e `www.copetro.org.br`, **porta `6000`**, HTTPS ligado. O app leva o `www` para `copetro.org.br`.
7. **Deploy.** Antes de trocar o DNS, teste pelo endereço provisório que o EasyPanel dá ao app.
8. **Área do Associado antiga (`/sistema`).** Ela é um sistema em PHP que continua na KingHost. Crie um segundo app no mesmo projeto, do mesmo repositório, com **Build: Dockerfile** no caminho `sistema-proxy/Dockerfile`, domínio `copetro.org.br` com **caminho `/sistema`**, porta `80`, HTTPS ligado. Esse nginx ([`sistema-proxy/nginx.conf`](sistema-proxy/nginx.conf)) repassa `copetro.org.br/sistema/...` para a KingHost: os associados seguem entrando pelo mesmo endereço. Por isso o plano de hospedagem da KingHost precisa continuar ativo enquanto o `/sistema` for usado.

**Trocar o domínio para o EasyPanel.** O DNS de `copetro.org.br` está na KingHost (*Gerenciar DNS* no painel do domínio). Mude só isto:

| Registro | Antes | Depois |
|---|---|---|
| `copetro.org.br` A | IP da KingHost | IP do servidor do EasyPanel |
| `copetro.org.br` AAAA (IPv6) | IP da KingHost | **apagar** (se ficar, parte dos visitantes continua indo para a KingHost) |
| `www` CNAME | `web10f70.kinghost.net` | A com o IP do EasyPanel |

**Não mexa** em MX, TXT (SPF), `mail`, `webmail`, `smtp` e `ftp`: o e-mail do domínio fica na UOL Host e não depende do site. A troca leva até 1 hora (TTL de 3600 s); o certificado HTTPS do EasyPanel sai sozinho quando o DNS chegar.

Conferência após o deploy:

| Teste | Esperado |
|---|---|
| `/healthz` | `ok` |
| `/` | site com fontes e imagens |
| `/admin` | tela de login (404 se a senha não foi definida) |
| `/robots.txt`, `/sitemap.xml` | URLs com o seu domínio |
| `/sistema/` | tela de login da Área do Associado antiga |
| `/quem-somos`, `/emprestimo/` | vão para `/a-copetro` e `/emprestimo` |

Atualizar: `git push` e *Deploy*. O que foi publicado pelo painel permanece, pois vive no volume.

Backup: tudo que é editável está em `/data` (`posts.json`, `posts.json.bak`, `uploads/`, `admin.log`). Ative o backup do volume no EasyPanel.

| Sintoma | Causa provável |
|---|---|
| 502 | Porta do domínio diferente de `6000` |
| `/admin` dá 404 | Senha não definida |
| Login não "pega" | `COOKIE_SECURE=1` acessando por `http://` |
| Conteúdos somem a cada deploy | Volume `/data` não montado |
| Canonical/sitemap com domínio errado | `SITE_URL` não definido |
| `/sistema` dá 404 do site novo | app `sistema-proxy` sem o caminho `/sistema` no domínio |
| `/sistema` dá 502 | KingHost fora do ar ou plano cancelado |

## Deploy na KingHost

> **Decisão de 22/12:** o site roda no [EasyPanel](#deploy-no-easypanel); a KingHost fica só com o DNS e com a Área do Associado antiga (`/sistema`). Esta seção fica como referência. **Atenção:** um app Python criado na raiz do domínio passa a atender o domínio inteiro, inclusive o `/sistema`, alguns minutos depois de criado. Em 22/12 isso tirou o site do ar por 6 minutos.

A KingHost roda o site em Python (Apache com mod_wsgi), com o painel `/admin` funcionando no servidor. É o caminho principal. A versão estática fica de reserva, para o caso de o Python do domínio ser antigo demais.

| | **Python** (principal) | Site estático (reserva) |
|---|---|---|
| Requisito | Python **3.9 ou mais novo** no domínio (o Pillow 11 não instala antes disso; os tutoriais da KingHost ainda citam 3.6 e 3.7) | qualquer plano |
| Painel `/admin` no servidor | sim | não: publica-se pelo computador e envia-se de novo |
| Atualização | `git push` na `main` (Publicação via Git + CronJob) | gerar `dist/` e enviar por FTP |
| Pasta `/sistema/` (Área do Associado antiga, PHP) | precisa de um ajuste da KingHost (passo 2) | continua funcionando |

### Python (caminho principal)

Como fica o servidor:

```
/home/<usuario>/
  apps_wsgi/copetro.wsgi    criado pelo painel; recebe o conteúdo de kinghost/copetro.wsgi
  apps_wsgi/copetro/        o repositório (Publicação via Git)
  .virtualenv/copetro/      bibliotecas (venv)
  copetro.env               senha do painel e chave secreta (fora do Git)
  copetro-data/             conteúdos e imagens publicados no /admin (faça backup)
  www/sistema/              Área do Associado antiga (PHP), intocada
```

O `.wsgi` descobre essas pastas pelo próprio nome e lugar: se a aplicação tiver outro nome no painel, as pastas acompanham (`apps_wsgi/<nome>/`, `.virtualenv/<nome>/`, `<nome>.env`, `<nome>-data/`).

**Primeira publicação**

1. **Backup.** Painel → *Backup* ou *Download Hospedagem*. Guarde também o banco do WordPress.
2. **Python no domínio.** A seção *Python* aparece no painel do domínio quando o servidor dele tem Python. Se não aparecer, abra um chamado (Categoria *Migração*, Subcategoria *Quero trocar de plataforma*) pedindo:
   - Python 3.9 ou mais novo, com mod_wsgi, para `copetro.org.br`;
   - a aplicação atendendo a **raiz do domínio** (`copetro.org.br/`), e não um subdomínio;
   - que `/sistema/` continue servido pela pasta `www/sistema` em PHP, se a Área do Associado antiga ainda for usada.
3. **Criar a aplicação.** Painel → *Python* → *Django* → *Criar uma nova aplicação*. Nome `copetro`, Framework `*Outros`. O painel cria `apps_wsgi/copetro.wsgi` e a pasta `apps_wsgi/copetro/`.
4. **Código.** Painel → *Publicação via GIT* → *Habilitar* → GitHub → autorize. Repositório `gabriellasaro-ui/site---copetro`, branch `main`, diretório `/apps_wsgi/copetro/` (na primeira vez a pasta precisa estar vazia). Sem Git, envie o repositório por FTP para a mesma pasta.
5. **Bibliotecas**, pelo SSH:
   ```bash
   python3 -V                                     # precisa ser 3.9 ou mais novo
   python3 -m venv ~/.virtualenv/copetro
   ~/.virtualenv/copetro/bin/pip install --upgrade pip
   ~/.virtualenv/copetro/bin/pip install -r ~/apps_wsgi/copetro/requirements.txt
   ```
   O venv tem de ser da mesma versão do Python do mod_wsgi. Se não for, o `~/error.log` diz qual versão usar.
6. **Senha e chave.** Crie `~/copetro.env` (gere os valores com os comandos de [Variáveis de ambiente](#variáveis-de-ambiente)) e proteja com `chmod 600 ~/copetro.env`:
   ```
   ADMIN_PASSWORD_HASH=...
   SECRET_KEY=...
   ```
7. **Entrada do site.** `cp ~/apps_wsgi/copetro/kinghost/copetro.wsgi ~/apps_wsgi/copetro.wsgi`
8. **Ligar.** `sh ~/apps_wsgi/copetro/kinghost/recarregar.sh --forcar` (instala as bibliotecas, gera o CSS e o JS minificados e recarrega).
9. **SSL.** Painel → *Certificados SSL*: ative para `copetro.org.br` e `www.copetro.org.br`. Quando `https://copetro.org.br` abrir, acrescente `FORCAR_HTTPS=1` ao `~/copetro.env` e rode `touch ~/apps_wsgi/copetro.wsgi`. Antes disso, não: o site entraria em laço de redirecionamento.
10. **Atualização automática.** Painel → *CronJob*, a cada 5 minutos: `sh /home/<usuario>/apps_wsgi/copetro/kinghost/recarregar.sh`. A partir daí, um `git push` na `main` chega ao ar em até uns 5 minutos: a Publicação via Git traz o código e o CronJob recarrega o site.
11. **WordPress.** Com o site novo no ar, mova os arquivos do WordPress para fora da `www`: `wp-admin/`, `wp-content/`, `wp-includes/`, os `wp-*.php`, `index.php`, `xmlrpc.php`, `license.txt`, `readme.html` e o `.htaccess` antigo. **Não mexa em `sistema/`.** Depois confira se `/sistema/` ainda abre: se quebrar, devolva os arquivos, porque o sistema pode depender deles.
12. **Conferir:**

| Teste | Esperado |
|---|---|
| `https://copetro.org.br/` | home com fontes e imagens |
| `/healthz` | `ok` |
| `/admin` | tela de login |
| `http://www.copetro.org.br/emprestimo` | vai para `https://copetro.org.br/emprestimo` |
| `/emprestimo/` | vai para `/emprestimo` |
| `/quem-somos`, `/localizacao` | vão para `/a-copetro` e `/onde-estamos` |
| `/wp-content/uploads/2022/01/CODIGOETICARev02.pdf` | vai para `/static/docs/CODIGOETICARev02.pdf` |
| `/busca?q=emprestimo` | lista de resultados |
| `/robots.txt`, `/sitemap.xml` | endereços com `https://copetro.org.br` |
| `/sistema/` | **login antigo, igual a antes** |
| DevTools → Rede → documento da home | `Content-Security-Policy` e `Strict-Transport-Security` |

| Sintoma | Causa provável |
|---|---|
| Erro 500 | a causa está em `~/error.log` |
| `error.log`: "precisa de Python 3.9" | o mod_wsgi do domínio usa Python antigo: peça a versão nova ou use o site estático |
| `error.log`: "não foi criado com o python3.x" | venv de outra versão: recrie com o comando da mensagem |
| `ModuleNotFoundError` | bibliotecas não instaladas no venv (passo 5) |
| `/admin` dá 404 | `~/copetro.env` sem `ADMIN_PASSWORD_HASH`, ou fora da pasta do usuário |
| Login do painel não "pega" | site aberto por `http://`: o cookie do painel só vale em HTTPS |
| Laço de redirecionamento | `FORCAR_HTTPS=1` sem HTTPS funcionando: tire a linha e rode `touch` no `.wsgi` |
| Mudança não aparece | o CronJob não rodou: `sh ~/apps_wsgi/copetro/kinghost/recarregar.sh --forcar` |
| `/sistema/` some | a aplicação Python tomou o domínio inteiro: peça à KingHost o ajuste do passo 2 |

Os redirecionamentos do site antigo, o `www` → `copetro.org.br` e os cabeçalhos de segurança são feitos pelo próprio Flask, sem depender de `.htaccess`. O backup que importa é o de `~/copetro-data/` (`posts.json`, `uploads/`, `admin.log`). O limite de tentativas de login do painel vive na memória de cada processo: se o mod_wsgi abrir vários processos, o limite vale por processo.

### Site estático (reserva)

Para o caso de o domínio não ter Python 3.9 ou mais novo.

```bash
pip install -r requirements.txt
python scripts/exportar_estatico.py                 # gera a pasta dist/
python scripts/exportar_estatico.py --servir 6020   # gera e abre a prévia em http://127.0.0.1:6020
```

O script minifica CSS e JS, gera cada página pelo próprio Flask (o HTML é idêntico ao do site em Python), o índice da busca (`busca-indice.json`, a busca roda no navegador com o mesmo resultado do servidor), a página 404 e o `.htaccess` (a partir de [`kinghost/htaccess.modelo`](kinghost/htaccess.modelo)). No fim confere se todo link interno tem página, arquivo ou redirecionamento: se algo faltar, mostra **ATENÇÃO** e sai com código 1. A prévia imita o `.htaccess` (URLs sem `.html`, 301, 404), mas não substitui o teste no servidor.

O `.htaccess` gerado faz: HTTPS e `www` → `https://copetro.org.br` (com a regra da KingHost para não entrar em laço atrás do proxy), URLs sem `.html` e sem barra final, `/conteudos/<slug>` e `/lp/<pagina>`, os redirecionamentos do site antigo, os mesmos cabeçalhos de segurança do app Python, cache de 30 dias para CSS/JS/imagens e compressão. Nada disso vale para a pasta `/sistema/`.

**Publicar:** passos 1 (backup), 9 (SSL, sem a parte do `FORCAR_HTTPS`) e 11 (WordPress) do caminho Python; depois envie todo o conteúdo de `dist/` para dentro da `www` (ative "mostrar arquivos ocultos" no FTP para o `.htaccess` ir junto) e confira com a mesma tabela, menos `/healthz` e `/admin`.

| Sintoma | Causa provável |
|---|---|
| Erro 500 em todas as páginas | o plano recusa alguma linha do `.htaccess`; o log de erros do painel diz qual |
| `/emprestimo` dá 404, mas `/emprestimo.html` abre | o `.htaccess` não foi enviado (arquivo oculto) |
| Laço de redirecionamento | HTTPS do painel e regra do `.htaccess` em conflito; confira o SSL do domínio |

**Atualizar:** gere de novo e envie `dist/` por cima. Páginas que deixaram de existir continuam no servidor até serem apagadas à mão.

**Publicar um conteúdo** (não há `/admin` no servidor): abra o painel no computador (veja [Rodando localmente](#rodando-localmente)), publique, gere com `python scripts/exportar_estatico.py --dados data` e envie `dist/` de novo. A pasta `data/` do computador passa a ser a fonte dos conteúdos: faça backup dela. Sem `--dados data`, o site sai só com os conteúdos do repositório.

### Endereços do site antigo

[`redirecionamentos.txt`](redirecionamentos.txt) lista os endereços do WordPress e o destino de cada um (`origem destino` por linha; `/*` no fim da origem vale para tudo que começa assim). O mesmo arquivo serve ao Flask (KingHost com Python, EasyPanel ou qualquer outra hospedagem) e ao `.htaccess` do site estático. As notícias migradas vão para `/conteudos/<slug>`; as demais, para `/conteudos`. PDFs em `/wp-content/uploads/...` vão para `/static/docs/` quando o nome é o mesmo. `/sistema` fica de fora de propósito.

Para incluir um endereço: acrescente a linha e publique (no Python, o CronJob recarrega; no estático, gere e envie de novo).

---

## Variáveis de ambiente

Modelo comentado em [`.env.example`](.env.example).

| Variável | Padrão | Função |
|---|---|---|
| `SITE_URL` | `https://copetro.org.br` | URL pública sem barra final. Canonical, Open Graph, JSON-LD, sitemap, llms.txt. |
| `ADMIN_PASSWORD_HASH` | vazio | Hash da senha do painel (preferível). |
| `ADMIN_PASSWORD` | vazio | Senha em texto. Sem uma das duas, `/admin` responde 404. |
| `SECRET_KEY` | derivada da senha | Assinatura das sessões do painel. |
| `WHATSAPP_NUMERO` | `553132014412` | Destino dos formulários, só dígitos com DDI. |
| `COOKIE_SECURE` | `1` | Cookie do painel só em HTTPS. `0` apenas em http local. |
| `TRUST_PROXY` | `1` | Confia em `X-Forwarded-*` (EasyPanel). `0` se exposto direto. |
| `CSP_MODE` | `enforce` | `enforce`, `report-only` ou `off`. |
| `DATA_DIR` | `/data` (container) | Posts e uploads. |
| `PORT` | `6000` | Porta interna. |
| `WEB_CONCURRENCY` / `WEB_THREADS` | `1` / `8` | Processos e threads do gunicorn. |
| `LOG_LEVEL` | `info` | Nível de log. |
| `ASSET_MIN` | `1` | `0` serve CSS/JS sem minificar. |
| `FORCAR_HTTPS` | `0` | `1` leva `http://` para `https://`. Ligue só depois de o HTTPS funcionar no domínio. O `www` sempre vai para o endereço de `SITE_URL`. |

Gerar hash e chave:

```bash
python -c "from werkzeug.security import generate_password_hash as g; print(g('SUA_SENHA'))"
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## Painel de publicação

Em **`/admin`**. Manual para a equipe, sem linguagem técnica: [`GUIA-DO-PAINEL.md`](GUIA-DO-PAINEL.md).

Permite criar, editar, publicar/despublicar e excluir conteúdos, enviar imagem de capa e pré-visualizar rascunhos.

- **Armazenamento** (`store.py`): `posts.json` no volume, gravação atômica com bloqueio por arquivo e cópia `.bak`. Se o arquivo ficar ilegível, nada é sobrescrito: o painel mostra erro e o site público segue com a última cópia boa em memória.
- **Semente:** os conteúdos originais (`static/data/posts.json`, `static/img/posts/`) são copiados para o volume **uma única vez**. Depois o volume manda: o que for excluído não volta no deploy.
- **Rascunhos** ficam fora de página pública, listagem, home, busca, sitemap e llms.txt. A prévia só existe no painel, com `noindex`.
- **Texto simples**, escapado na saída: não há HTML vindo do usuário, logo não há XSS por conteúdo.
- **Imagens:** validadas pelo conteúdo, regravadas como JPEG (descarta EXIF), máximo 1600 px e 8 MB; gera variante de 640 px para cartões e celular.

| Proteção | Como |
|---|---|
| Autenticação | Senha única, comparação em tempo constante, suporta hash |
| Força bruta | 5 erros por IP bloqueiam 15 min, com atraso por erro |
| CSRF | Token por sessão em todo POST |
| Sessão | Cookie `HttpOnly`, `SameSite=Lax`, `Secure`, caminho `/admin`, 8 h |
| Indexação | `X-Robots-Tag: noindex`, `no-store`, bloqueado no robots.txt |
| Auditoria | `admin.log` registra login, falhas e cada alteração |

O limite de login vive em memória por processo; por isso o padrão é 1 processo com 8 threads. Para escalar com vários processos ele precisaria de armazenamento compartilhado.

---

## Estrutura

```
app.py                  Rotas, SEO, segurança, cabeçalhos
admin.py                Painel de publicação (blueprint)
store.py                Posts e imagens (volume)
gunicorn.conf.py        Servidor
docker-entrypoint.sh    Prepara o volume e abre mão do root
Dockerfile, docker-compose.yml, .env.example
redirecionamentos.txt   Endereços do site antigo (301)
kinghost/               KingHost: entrada WSGI, recarga pelo CronJob, modelo do .htaccess
sistema-proxy/          nginx que repassa /sistema para a KingHost (EasyPanel)
GUIA-DO-PAINEL.md       Manual da equipe

templates/              _base, páginas do site e admin/
static/css/             style.css, admin.css
static/js/              main.js, admin.js
static/fonts/           Poppins e Inter auto-hospedadas
static/img/             Logo, fotos WebP, hero, og-image, posts/ (semente)
static/docs/            PDFs de políticas e manuais
static/data/            posts.json (semente), documentos.json, convenios.json
scripts/                exportar_estatico.py, auditar_seo.py, minificar.py, extrair_posts.py,
                        baixar_documentos.py
fontes/                 Material de trabalho (banners e imagens originais).
                        Fora da imagem Docker e da URL pública.
```

---

## Rotas

| Rota | Página |
|---|---|
| `/` | Home |
| `/a-copetro` | Quem somos, princípios, organização, conselhos e diretoria, estatuto, ferramentas de atendimento |
| `/cooperativismo` | Cooperativismo |
| `/emprestimo` | Modalidades e formulário de solicitação (sem simulador: a simulação é feita pela Copetro no FACWEB) |
| `/conteudos`, `/conteudos/<slug>` | Listagem e artigos |
| `/convenios` | Parceiros |
| `/regulamentacoes` | Documentos em PDF |
| `/ouvidoria` | Ouvidoria |
| `/canal-de-denuncias` | Canal de ilicitudes (`/ilicitudes` redireciona 301) |
| `/onde-estamos`, `/fale-conosco` | Sede, mapa, contato |
| `/acessibilidade` | Declaração |
| `/politica-de-privacidade`, `/politica-de-cookies` | LGPD |
| `/area-do-associado` | Página de acesso com botão para o portal FACWEB (o login acontece lá, não neste site) |
| `/busca?q=` | Busca interna (`noindex`) |
| `/admin` | Painel |
| `/media/<arquivo>` | Imagens enviadas pelo painel |
| `/healthz` | Saúde (Docker/EasyPanel) |
| `/robots.txt`, `/sitemap.xml`, `/llms.txt` | Gerados |
| Endereços do WordPress | 301 para a página nova ([lista](redirecionamentos.txt)) |

**Nova página:** crie o template, acrescente uma linha em `PAGES` (`app.py`) e, se houver sinônimos de busca, em `BUSCA_EXTRA`. Sitemap, llms.txt e busca se atualizam. Se o template depender de contexto da view, inclua o nome em `TEMPLATES_COM_CONTEXTO`, senão a rota curinga `/<slug>` o serve vazio.

---

## Conteúdo e dados

| O que | Onde | Como editar |
|---|---|---|
| Conteúdos | volume `/data/posts.json` | **Painel `/admin`** |
| Convênios | `static/data/convenios.json` | Editar JSON e reimplantar |
| Documentos (PDF) | `static/docs/` + `documentos.json` | Editar e reimplantar |
| Páginas institucionais | `templates/*.html` | Editar e reimplantar |

Telefones, horário, Ouvidoria, canal de ilicitudes e ponto de referência ficam centralizados em `CONTATOS` (`app.py`) e chegam aos templates como `contatos`. Os JSON-LD de `_base.html` e `onde-estamos.html`, a Política de Privacidade e a Declaração de Acessibilidade ainda repetem telefone e endereço: ao mudar um deles, confira esses arquivos também.

| Campo | Valor |
|---|---|
| CNPJ | 26.758.433/0001-02 |
| Sede | Av. Paraná, 485, Centro, Belo Horizonte, MG |
| Telefone / WhatsApp / e-mail | (31) 3201-4412 / faleconosco@copetro.org.br |
| Horário | Segunda a sexta, das 08h às 12h e das 13h às 17h |
| Ouvidoria | 0800 042 0003 / ouvidoria@copetro.org.br |
| Canal de denúncia de ilicitudes | (31) 3889-7755, 12h30 às 18h30, anônimo (número e nome a confirmar: o manual Rev02 traz 3889-7155) |
| Referência | Ao lado dos Correios da Avenida Paraná |
| Estatuto | `static/docs/Estatuto-Social-Copetro-AGE-2024.pdf` (AGE de 14/03/2024, registro JUCEMG de 11/04/2025) |

---

## Formulários e WhatsApp

Todos entregam no WhatsApp. O site não tem formulário de login: a Área do Associado abre o portal FACWEB da Copetro em nova aba (`AREA_ASSOCIADO_URL` em `app.py`, disponível nos templates como `area_associado_url`). Por segurança, o handler genérico ignora qualquer campo `password`.

Para ligar um formulário novo:

```html
<form data-whats-form data-whats-titulo="Assunto" novalidate>
```

O JS usa o `<label>` de cada campo como título, pula os vazios, valida obrigatórios, telefone, e-mail e consentimento LGPD, e abre `wa.me` com o texto pronto. Não há gravação em banco; para integrar um CRM, acrescente um `fetch` antes do `window.open` em `static/js/main.js`.

- **Solicitação de empréstimo** (`/emprestimo#solicitar`): nome, WhatsApp, e-mail, associado, vínculo, modalidade, valor, prazo (opcional), horário e consentimento. Não pede renda e não simula: a Copetro faz a simulação no FACWEB com as taxas vigentes.
- **Botão flutuante de WhatsApp** em todas as páginas (`.whats-flutuante` em `_base.html`) e botão "Falar no WhatsApp" logo após os formulários de empréstimo e Fale Conosco. Links montados com `whatsapp_link(mensagem)` (global Jinja em `app.py`).
- Ícones SVG reutilizáveis em `templates/_icones.html`. Cada template que usar precisa de `{% import "_icones.html" as ic %}`.
- Máscaras de telefone e CPF são só apresentação: não confie nelas em back-end.
- O WhatsApp não gera protocolo. Se a Ouvidoria precisar de protocolo formal, ela exigirá back-end próprio.

---

## SEO e GEO

- Title, description, canonical, Open Graph e Twitter Card por página; um H1; hierarquia sem saltos; títulos até 62 caracteres.
- **JSON-LD:** FinancialService/Organization, WebSite, WebPage, BreadcrumbList, FAQPage, Service, DefinedTermSet, ContactPage, Blog e BlogPosting.
- Cada conteúdo tem imagem própria de compartilhamento e `article:*`.
- `sitemap.xml` com `lastmod` real; `robots.txt` libera GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended, Applebot-Extended e CCBot e bloqueia `/admin`, `/busca`; `llms.txt` descreve a cooperativa.
- `noindex` em busca, 404 e prévia.

`python scripts/auditar_seo.py` percorre o sitemap com o cliente de teste do Flask e confere títulos, descrições, H1, canonical, OG, JSON-LD, imagens e links internos. Saída com código 1 em problema alto. Estado atual: **0 problemas**.

---

## LGPD

- Políticas de Privacidade (controlador, finalidades, bases legais, direitos do art. 18, Encarregado) e de Cookies (tabela e categorias).
- Banner de consentimento com aceitar tudo, só necessários e configurar. A escolha fica em `localStorage` e pode ser revista em **Gerenciar cookies** no rodapé.
- O evento `copetro:consentimento` é o gancho para Analytics/Pixel:

```js
document.addEventListener("copetro:consentimento", function (e) {
  if (e.detail.desempenho) { /* Analytics */ }
  if (e.detail.marketing)  { /* Pixel */ }
});
```

Ao ativar uma ferramenta, acrescente seus cookies à Política de Cookies **e** libere o domínio na CSP (`_CSP` em `app.py`).

- Fontes auto-hospedadas (o IP não vai ao Google). Terceiros declarados: **VLibras** e **OpenStreetMap**.

---

## Segurança

- **CSP** em modo enforce, sem script inline, só `self` e o caminho oficial do VLibras (validada com o painel do VLibras aberto).
- HSTS (só se a conexão original foi HTTPS), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, COOP.
- Arquivos versionados (`?v=`) com cache de 30 dias `immutable`; HTML sempre revalida.
- Container: processo web sem root (o entrypoint ajusta o dono do volume e rebaixa com `setpriv`), healthcheck, `.dockerignore` sem `.env`, `data/` e material de trabalho.

Recurso externo novo é bloqueado pela CSP até ser liberado. É proposital; use `CSP_MODE=report-only` para descobrir o que bloqueia.

---

## Acessibilidade e auditorias

| Ferramenta | Resultado |
|---|---|
| axe-core 4.13 (WCAG 2.0/2.1/2.2 A e AA + boas práticas) | **0 violações** em 46 varreduras (páginas × desktop/mobile × estados: banner, busca, acordeão, simulador etapa 2, menu mobile). Após a revisão de dezembro (axe-core 4.14, com `prefers-reduced-motion` e sem o VLibras): **0 violações** em 20 varreduras das páginas alteradas |
| Lighthouse 13.5 | Acessibilidade **100**, SEO **100**, Boas práticas 96 (resto é imagem do VLibras, de terceiro) |
| Teclado e reflow (scripts próprios) | 42/42: ordem de foco, indicador visível, sem armadilha, Esc devolve foco, 320 px, zoom 200% e 400%, espaçamento de texto |

Ferramenta automática encontra só parte dos problemas e **não substitui** teste com leitor de tela e com pessoas que usam tecnologia assistiva.

Os scripts de teste ficam fora do projeto. Para reproduzir: instale `axe-core` e `lighthouse` por npm, injete o `axe.min.js` com Playwright (`add_init_script`, por causa da CSP) e rode `axe.run()`; para Lighthouse use `lighthouse http://127.0.0.1:6000/ --preset=desktop`.

---

## Performance

Lighthouse mobile: Performance **95 a 99**, CLS ≤ 0,03. Sustentam isso: fontes locais com preload, fotos WebP dimensionadas (922 KB para 311 KB), `srcset` nos conteúdos, CSS/JS minificados no build (`scripts/minificar.py`; a versão `.min` só é usada se for mais nova que a fonte), compressão e versionamento automático de arquivos.

---

## Convenções de design

| Token | Uso |
|---|---|
| `--green-600` `#009a44` | Detalhes e ícones (não texto) |
| `--green-btn` `#00873c` | Fundo de botão com texto branco |
| `--green-text` `#007a36` | Verde como texto em fundo claro |
| `--muted` | Texto de apoio (5,3:1) |

Poppins nos títulos, Inter no corpo.

- Sem travessões no texto do site.
- **FAQ é sempre a última seção antes do rodapé.**
- Nunca use `.lead` como nome de componente: é a classe do texto de destaque do site inteiro.
- `img { height: auto }`; altura fixa só com `object-fit: cover` proposital.
- A atribuição ao OpenStreetMap abaixo do mapa é exigência de licença. Não remova.
- O botão "Área do Associado" (topo, rodapé, home, FAQ e `/area-do-associado`) aponta para `AREA_ASSOCIADO_URL`. Para trocar o endereço, mude só essa constante (ou a variável de ambiente de mesmo nome).

---

## Pendências

Dependem da Copetro:

1. Senha do painel e `SECRET_KEY` de produção (só no caminho com Python).
2. **Governança** (`/a-copetro#conselheiros`): conferir a grafia de "Martinho Olveira Linhares" e se os nomes levam acento (estão sem acento, como no documento da Copetro); enviar o texto sobre o processo de escolha da Diretoria Executiva (hoje resumido dos arts. 37 e 42 do estatuto).
3. **Nome e e-mail do Encarregado (DPO)** (item da Política de Privacidade).
4. **Taxas das modalidades:** crédito emergencial, antecipação de 13º e antecipação de PLR saíram do site em 21/12 até a Copetro redefinir as taxas. Em destaque: sazonais (material escolar, renovação de matrícula, IPTU e IPVA, com a mesma taxa e condições), imposto de renda, reforma e construção e parcela única (incluída em 22/12). Pessoal e educação seguem como outras modalidades.
5. Tabela de tarifas.
6. Demonstrações financeiras atuais (só há 2022).
7. Revisão jurídica das políticas.
8. Decisão sobre protocolo formal da Ouvidoria.
9. Confirmar que o número 553132014412 está no WhatsApp Business.
10. Enviar o sitemap ao Search Console e validar o JSON-LD.
11. Teste em Safari/iOS e Android reais (só foi testado em Chromium emulado).
12. Primeira publicação na KingHost: confirmar a versão do Python do domínio (3.9 ou mais novo) e se a Área do Associado antiga em `/sistema/` ainda é usada.
13. **Canal de ilicitudes:** confirmar número (3889-7755 ou 3889-7155) e nome. Mudar só em `CONTATOS` (`app.py`); o manual em PDF do canal ainda traz 3889-7155.
14. Item "(31) 3201-4412, opção 2": em espera.
15. Confirmar se o novo estatuto substitui o antigo (o arquivo antigo `EstatutoPDF.pdf` foi removido e pode ser recuperado pelo git).
16. Imagens e direção da nova home (setor de petróleo); as fotos atuais são provisórias.
17. Domínio: hospedagem no EasyPanel, DNS na KingHost. **Não criar app Python na raiz do domínio na KingHost**: em 22/12 isso derrubou o site e o `/sistema` por 6 minutos.
