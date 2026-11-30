# nginx sin root: escucha en 8080 (un puerto < 1024 exige root).
FROM nginxinc/nginx-unprivileged:1.31-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY cabeceras_seguridad.conf /etc/nginx/cabeceras_seguridad.conf
COPY . /usr/share/nginx/html

USER 101
