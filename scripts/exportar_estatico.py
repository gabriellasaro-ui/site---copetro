"""Gera a versão estática do site: a reserva para a KingHost sem Python 3.9 ou mais novo.

Uso:
    python scripts/exportar_estatico.py                  gera a pasta dist/
    python scripts/exportar_estatico.py --servir 6020    gera e abre uma prévia local
    python scripts/exportar_estatico.py --dados data     usa os posts do painel local

O conteúdo de dist/ vai para a pasta www da KingHost (passo a passo no README):

    index.html, <pagina>.html     páginas (o .htaccess mantém a URL /pagina)
    _conteudos/<slug>.html        artigos (URL /conteudos/<slug>)
    busca.html, busca-indice.json busca, que roda no navegador
    404.html                      página de erro
    robots.txt, sitemap.xml, llms.txt
    static/, media/               arquivos do site e imagens dos conteúdos
    .htaccess                     segurança, cache, HTTPS e redirecionamentos

O que muda em relação ao site em Python: não há painel /admin no servidor. Para
publicar um conteúdo novo, use o painel no computador (python app.py), gere de
novo com --dados data e envie a pasta outra vez.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlparse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELO_HTACCESS = os.path.join(RAIZ, "kinghost", "htaccess.modelo")
ARQUIVOS_RAIZ = ("/robots.txt", "/sitemap.xml", "/llms.txt")
LINK = re.compile(r'(?:href|src|action|content)="([^"]+)"')
SRCSET = re.compile(r'srcset="([^"]+)"')


def arquivo_de(caminho: str) -> str | None:
    """Arquivo que responde por uma URL do site (a mesma regra do .htaccess)."""
    if caminho == "/":
        return "index.html"
    if caminho in ARQUIVOS_RAIZ:
        return caminho[1:]
    m = re.fullmatch(r"/conteudos/([A-Za-z0-9-]+)", caminho)
    if m:
        return f"_conteudos/{m.group(1)}.html"
    m = re.fullmatch(r"/([A-Za-z0-9-]+)", caminho)
    if m:
        return f"{m.group(1)}.html"
    return None


def caminho_interno(url: str, site_url: str) -> str | None:
    """Caminho de um link do próprio site, sem query nem âncora; None se externo."""
    if url.startswith(site_url):
        url = url[len(site_url):] or "/"
    if not url.startswith("/") or url.startswith("//"):
        return None
    return unquote(url.split("#", 1)[0].split("?", 1)[0]) or "/"


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera o site estático para a KingHost.")
    ap.add_argument("--saida", default=os.path.join(RAIZ, "dist"))
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://copetro.org.br"))
    ap.add_argument("--dados", help="pasta de dados do painel (padrão: conteúdo do repositório)")
    ap.add_argument("--servir", type=int, metavar="PORTA", help="abre uma prévia local depois de gerar")
    args = ap.parse_args()

    site_url = args.site_url.rstrip("/")
    saida = os.path.abspath(args.saida)

    # 1) CSS e JS minificados: o site publica as versões .min
    subprocess.run([sys.executable, os.path.join(RAIZ, "scripts", "minificar.py")],
                   check=True, cwd=RAIZ, stdout=subprocess.DEVNULL)

    # 2) Dados: por padrão, uma cópia limpa semeada com o conteúdo do repositório
    temporario = None
    if args.dados:
        data_dir = os.path.abspath(args.dados)
    else:
        temporario = tempfile.mkdtemp(prefix="copetro-dados-")
        data_dir = temporario

    os.environ.update({"SITE_URL": site_url, "DATA_DIR": data_dir, "ASSET_MIN": "1",
                       "FLASK_ENV": "production", "TRUST_PROXY": "0", "CSP_MODE": "enforce"})
    sys.path.insert(0, RAIZ)
    import app as site  # noqa: E402  (depende das variáveis acima)
    import store  # noqa: E402

    flask_app = site.app
    flask_app.config["SITE_ESTATICO"] = True
    cliente = flask_app.test_client()

    if os.path.isdir(saida):
        shutil.rmtree(saida)
    os.makedirs(saida)

    # 3) Páginas: parte do registro e dos conteúdos e segue os links internos
    fila = ["/", "/busca", "/conteudos", *ARQUIVOS_RAIZ]
    fila += [f"/{slug}" for slug, *_ in site.PAGES if slug != "index"]
    fila += [f"/conteudos/{p['slug']}" for p in site.carregar_posts()]
    for nome in sorted(os.listdir(site.TEMPLATES_DIR)):
        slug = nome[:-5]
        if nome.endswith(".html") and not nome.startswith("_") and slug not in site.TEMPLATES_COM_CONTEXTO:
            fila.append(f"/{slug}")

    vistos, salvos, arquivos_ref, problemas = set(), {}, {}, []
    exatos, prefixos = site.carregar_redirecionamentos()

    def redirecionado(caminho: str) -> bool:
        chave = caminho.rstrip("/") or "/"
        return chave in exatos or any(caminho.startswith(p) for p, _ in prefixos)

    while fila:
        caminho = fila.pop(0)
        if caminho in vistos:
            continue
        vistos.add(caminho)
        destino = arquivo_de(caminho)
        if destino is None:
            continue
        resp = cliente.get(caminho, base_url=site_url)
        if resp.status_code in (301, 302):
            continue                       # redirecionamento: o .htaccess cuida
        if resp.status_code != 200:
            problemas.append(f"{caminho} respondeu {resp.status_code}")
            continue
        corpo = resp.get_data()
        alvo = os.path.join(saida, destino)
        os.makedirs(os.path.dirname(alvo), exist_ok=True)
        with open(alvo, "wb") as fh:
            fh.write(corpo)
        salvos[caminho] = destino

        if resp.mimetype == "text/html":
            html = corpo.decode("utf-8")
            urls = LINK.findall(html)
            for grupo in SRCSET.findall(html):
                urls += [parte.strip().split(" ")[0] for parte in grupo.split(",")]
            for url in urls:
                interno = caminho_interno(url.replace("&amp;", "&"), site_url)
                if interno is None or interno.startswith("/admin"):
                    continue
                if interno.startswith(("/static/", "/media/")):
                    arquivos_ref.setdefault(interno, caminho)
                elif interno not in vistos:
                    fila.append(interno)

    # 4) Página de erro e índice da busca
    resp = cliente.get("/esta-pagina-nao-existe", base_url=site_url)
    with open(os.path.join(saida, "404.html"), "wb") as fh:
        fh.write(resp.get_data())

    with flask_app.test_request_context(base_url=site_url):
        indice = [{
            "titulo": i["titulo"], "url": i["url"], "tipo": i["tipo"], "resumo": i["resumo"],
            "t": site.sem_acento(i["titulo"].lower()), "b": site.sem_acento(i["busca"]),
        } for i in site.indice_busca()]
    with open(os.path.join(saida, "busca-indice.json"), "w", encoding="utf-8") as fh:
        json.dump(indice, fh, ensure_ascii=False, separators=(",", ":"))

    # 5) Arquivos: static (sem os JSON que só o servidor lê) e imagens dos conteúdos
    shutil.copytree(site.STATIC_DIR, os.path.join(saida, "static"),
                    ignore=shutil.ignore_patterns("data"))
    shutil.copytree(store.UPLOADS_DIR, os.path.join(saida, "media"))

    # 6) .htaccess a partir do modelo
    host = urlparse(site_url).netloc
    if host.startswith("www."):
        host = host[4:]
    regras = []
    for origem, destino in exatos.items():
        if origem in salvos:
            problemas.append(f"redirecionamento esconde a página {origem}")
        alvo = site_url + destino if destino.startswith("/") else destino
        regras.append(f"RewriteRule ^{re.escape(origem.lstrip('/'))}/?$ {alvo} [R=301,L,NE]")
    for prefixo, destino in prefixos:
        alvo = site_url + destino if destino.startswith("/") else destino
        regras.append(f"RewriteRule ^{re.escape(prefixo.lstrip('/'))} {alvo} [R=301,L,NE]")
    with open(MODELO_HTACCESS, encoding="utf-8") as fh:
        htaccess = fh.read()
    htaccess = (htaccess.replace("{{SITE_URL}}", site_url)
                .replace("{{HOST_REGEX}}", re.escape(host))
                .replace("{{CSP}}", site._CSP)
                .replace("{{REDIRECIONAMENTOS}}", "\n".join(regras)))
    with open(os.path.join(saida, ".htaccess"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(htaccess)

    # 7) Conferência: todo link interno tem arquivo ou redirecionamento
    for ref, pagina in sorted(arquivos_ref.items()):
        if not os.path.isfile(os.path.join(saida, ref.lstrip("/"))):
            problemas.append(f"{pagina} aponta para {ref}, que não existe")
    for caminho in sorted(vistos):
        destino = arquivo_de(caminho)
        if destino and caminho not in salvos and not redirecionado(caminho):
            problemas.append(f"link interno sem página: {caminho}")

    if temporario:
        shutil.rmtree(temporario, ignore_errors=True)

    paginas = sum(1 for d in salvos.values() if d.endswith(".html"))
    conteudos = sum(1 for d in salvos.values() if d.startswith("_conteudos/"))
    tamanho = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(saida) for f in fs)
    print(f"Site estático em {saida}")
    print(f"  {paginas} páginas ({conteudos} conteúdos), {len(regras)} redirecionamentos, "
          f"{tamanho / 1024 / 1024:.1f} MB")
    print(f"  Conteúdos: {'pasta ' + data_dir if args.dados else 'os do repositório (static/data/posts.json)'}")
    for p in problemas:
        print(f"  ATENÇÃO: {p}")
    if not problemas:
        print("  Conferência: todos os links internos têm destino.")

    if args.servir:
        servir(saida, args.servir, exatos, prefixos, site._CSP)
    return 1 if problemas else 0


def servir(saida: str, porta: int, exatos: dict, prefixos: list, csp: str) -> None:
    """Prévia local que imita o .htaccess: URLs limpas, 301 e página 404."""
    import mimetypes
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

    mimetypes.add_type("image/webp", ".webp")
    mimetypes.add_type("font/woff2", ".woff2")

    class Previa(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=saida, **k)

        def log_message(self, *a):
            pass

        def end_headers(self):
            if getattr(self, "_html", False):
                self.send_header("Content-Security-Policy", csp)
            super().end_headers()

        def do_GET(self):
            url = urlparse(self.path)
            caminho = unquote(url.path)
            chave = caminho.rstrip("/") or "/"
            destino = exatos.get(chave) or next(
                (a for p, a in prefixos if caminho.startswith(p)), None)
            if destino is None and caminho != chave and arquivo_de(chave):
                destino = chave
            if destino:
                self.send_response(301)
                self.send_header("Location", destino)
                self.end_headers()
                return
            campanha = re.fullmatch(r"/lp/([A-Za-z0-9-]+)/?", caminho)
            arquivo = (f"{campanha.group(1)}.html" if campanha
                       else arquivo_de(caminho) or caminho.lstrip("/"))
            if not os.path.isfile(os.path.join(saida, arquivo)):
                self._html = True
                corpo = open(os.path.join(saida, "404.html"), "rb").read()
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
                return
            self._html = arquivo.endswith(".html")
            self.path = "/" + arquivo + (f"?{url.query}" if url.query else "")
            super().do_GET()

    print(f"Prévia em http://127.0.0.1:{porta}/  (Ctrl+C para sair)")
    ThreadingHTTPServer(("127.0.0.1", porta), Previa).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
