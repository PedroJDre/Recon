FROM nginx:stable-alpine

COPY frontend/ /usr/share/nginx/html/
COPY frontend/nginx.conf.template /etc/nginx/templates/default.conf.template

ENV API_UPSTREAM=http://api:8000
ENV NGINX_ENVSUBST_FILTER=^API_UPSTREAM$

EXPOSE 80
