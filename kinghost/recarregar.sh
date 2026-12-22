#!/bin/sh
# Recarrega o site na KingHost quando chega código novo (Publicação via Git ou FTP).
#
# CronJob do painel, a cada 5 minutos:
#   sh /home/<usuario>/apps_wsgi/copetro/kinghost/recarregar.sh
#
# Se algum arquivo do site for mais novo que o .wsgi: instala as bibliotecas (se o
# requirements.txt mudou), gera o CSS/JS minificado e encosta no .wsgi, que é o
# jeito de o mod_wsgi recarregar o app. Sem mudança, não faz nada.
# Rode à mão com --forcar para recarregar de qualquer jeito.

APP=$(cd "$(dirname "$0")/.." && pwd)        # .../apps_wsgi/copetro
NOME=$(basename "$APP")
WSGI="$(dirname "$APP")/$NOME.wsgi"
HOME_USUARIO=$(dirname "$(dirname "$APP")")
VENV="$HOME_USUARIO/.virtualenv/$NOME"
[ -d "$VENV" ] || VENV="$APP/venv"

[ -f "$WSGI" ] || { echo "Sem $WSGI: crie a aplicação no painel."; exit 1; }

if [ "$1" != "--forcar" ]; then
    NOVO=$(find "$APP" -type f -newer "$WSGI" \
        ! -path "*/.git/*" ! -path "*/__pycache__/*" ! -path "$APP/venv/*" \
        ! -name "*.min.css" ! -name "*.min.js" -print 2>/dev/null | head -n 1)
    [ -n "$NOVO" ] || exit 0
fi

if [ "$APP/requirements.txt" -nt "$WSGI" ] || [ "$1" = "--forcar" ]; then
    "$VENV/bin/pip" install -q -r "$APP/requirements.txt" || exit 1
fi
"$VENV/bin/python" "$APP/scripts/minificar.py" > /dev/null || exit 1
touch "$WSGI"
echo "$(date '+%Y-%m-%d %H:%M') site recarregado"
