# vim: syntax=python
"""Entrada do site para o Python (mod_wsgi) da KingHost.

Copie este conteúdo para o arquivo .wsgi que o painel cria em apps_wsgi/ (por
exemplo apps_wsgi/copetro.wsgi). Nada precisa ser ajustado: as pastas saem do
nome e do lugar do próprio arquivo.

    /home/<usuario>/
        apps_wsgi/copetro.wsgi    este arquivo (criado pelo painel)
        apps_wsgi/copetro/        o repositório (Publicação via Git ou FTP)
        .virtualenv/copetro/      as bibliotecas (venv)
        copetro.env               senha do painel e chave secreta (fora do Git)
        copetro-data/             conteúdos e imagens publicados pelo painel

Depois de qualquer mudança: touch apps_wsgi/copetro.wsgi (recarrega o site).
Erros aparecem em ~/error.log. Passo a passo completo no README, seção KingHost.
"""
import os
import sys

WSGI_DIR = os.path.dirname(os.path.abspath(__file__))      # .../apps_wsgi
HOME = os.path.dirname(WSGI_DIR)                           # /home/<usuario>
NOME = os.path.splitext(os.path.basename(__file__))[0]     # copetro
APP_DIR = os.path.join(WSGI_DIR, NOME)

if sys.version_info < (3, 9):
    raise RuntimeError(
        "O site da Copetro precisa de Python 3.9 ou mais novo, e este mod_wsgi usa "
        f"o Python {sys.version.split()[0]}. Peça à KingHost a versão nova "
        "(ou publique a versão estática, veja o README).")

# Bibliotecas: ~/.virtualenv/<nome> (padrão da KingHost) ou apps_wsgi/<nome>/venv
versao = f"python{sys.version_info.major}.{sys.version_info.minor}"
for venv in (os.path.join(HOME, ".virtualenv", NOME), os.path.join(APP_DIR, "venv")):
    if os.path.isdir(venv):
        pacotes = os.path.join(venv, "lib", versao, "site-packages")
        if not os.path.isdir(pacotes):
            raise RuntimeError(
                f"O venv {venv} não foi criado com o {versao} do mod_wsgi. "
                f"Recrie com: {versao} -m venv {venv}")
        import site
        site.addsitedir(pacotes)
        break
sys.path.insert(0, APP_DIR)

# Configuração: ~/<nome>.env (CHAVE=valor por linha; # comenta)
arquivo_env = os.path.join(HOME, f"{NOME}.env")
if os.path.isfile(arquivo_env):
    with open(arquivo_env, encoding="utf-8") as fh:
        for linha in fh:
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                chave, valor = linha.split("=", 1)
                os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))

os.environ.setdefault("SITE_URL", "https://copetro.org.br")
os.environ.setdefault("DATA_DIR", os.path.join(HOME, f"{NOME}-data"))
os.environ.setdefault("FLASK_ENV", "production")

from app import app as application  # noqa: E402
