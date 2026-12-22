# Repasse de copetro.org.br/sistema para a Área do Associado antiga na KingHost.
# No EasyPanel: serviço próprio, Build "Dockerfile" com caminho sistema-proxy/Dockerfile,
# domínio copetro.org.br, caminho /sistema, porta 80. Detalhes no README.
FROM nginx:1.27-alpine
COPY sistema-proxy/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s CMD wget -qO- http://127.0.0.1/healthz || exit 1
