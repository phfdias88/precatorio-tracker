#!/bin/bash
set -e

cd /opt/precatorio

echo "=== APLICANDO FIX DE REDE PARA API COMUNICA ==="

# 1. Backup
cp docker-compose.yml docker-compose.yml.bak.$(date +%s)
cp nginx/nginx.conf nginx/nginx.conf.bak.$(date +%s)
cp .env .env.bak.$(date +%s)

# 2. Parar tudo
docker compose down

# 3. Atualizar docker-compose.yml
# App fica com network_mode: host (acessa API externa sem bloqueio WAF)
# Remover ports do app (network_mode host não suporta port mapping)
cat > docker-compose.yml << 'YAML'
version: "3.9"

services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-precatorio}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-precatorio_secret}
      POSTGRES_DB: ${POSTGRES_DB:-precatorio_db}
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-precatorio}"]
      interval: 5s
      timeout: 3s
      retries: 5

  app:
    build: .
    restart: unless-stopped
    network_mode: host
    env_file:
      - .env
    volumes:
      - ./app:/code/app

  nginx:
    image: nginx:alpine
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certbot/conf:/etc/letsencrypt:ro
      - ./certbot/www:/var/www/certbot:ro

  certbot:
    image: certbot/certbot
    restart: unless-stopped
    volumes:
      - ./certbot/conf:/etc/letsencrypt
      - ./certbot/www:/var/www/certbot
    entrypoint: "/bin/sh -c 'trap exit TERM; while :; do certbot renew; sleep 12h & wait $${!}; done;'"

volumes:
  pgdata:
YAML

# 4. Atualizar .env - DATABASE_URL deve usar localhost
# (network_mode: host = app ve o PostgreSQL na porta 5432 do host)
sed -i 's|@db:|@localhost:|g' .env
echo "DATABASE_URL atualizada:"
grep "DATABASE_URL" .env

# 5. Atualizar nginx - usar host.docker.internal para acessar o app
# No Docker Linux, host.docker.internal pode não funcionar,
# entao usamos o IP do host na bridge Docker (172.17.0.1)
cat > nginx/nginx.conf << 'NGINX'
events {
    worker_connections 1024;
}

http {
    # Timeouts para downloads de PDF grandes
    proxy_read_timeout 300s;
    proxy_connect_timeout 60s;
    proxy_send_timeout 300s;
    client_max_body_size 100M;

    # Gzip
    gzip on;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
    gzip_min_length 1000;

    upstream app {
        # App roda com network_mode: host, escuta em 127.0.0.1:8000
        # Nginx acessa via gateway Docker bridge
        server 172.17.0.1:8000;
    }

    # HTTP → redireciona para HTTPS (ativar depois do certbot)
    server {
        listen 80;
        server_name _;

        # Certbot challenge
        location /.well-known/acme-challenge/ {
            root /var/www/certbot;
        }

        # Assets com hash no nome — cache longo + immutable
        location /assets/ {
            proxy_pass http://app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }

        # index.html — sempre revalidar (pega novos hashes de assets)
        location = / {
            proxy_pass http://app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            add_header Cache-Control "no-cache, no-store, must-revalidate";
        }

        # Tudo mais (API, SPA fallback)
        location / {
            proxy_pass http://app;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
NGINX

# 6. Subir tudo
echo ""
echo "Subindo containers..."
docker compose up -d

echo "Aguardando 10s..."
sleep 10

# 7. Verificar status
docker compose ps

echo ""
echo "=== TESTE DE CONECTIVIDADE ==="

# Testar se app responde
echo -n "App (localhost:8000): "
curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/api/v1/health || echo "ERRO"
echo ""

# Testar se nginx faz proxy
echo -n "Nginx (porta 80): "
curl -s -o /dev/null -w '%{http_code}' http://localhost:80/api/v1/health || echo "ERRO"
echo ""

# Testar API Comunica de dentro do app
echo -n "API Comunica (do app): "
# Agora o container name pode ser diferente com network_mode host
APP_CONTAINER=$(docker compose ps -q app)
if [ -n "$APP_CONTAINER" ]; then
    docker exec "$APP_CONTAINER" python3 -c "
import urllib.request, json
url = 'https://comunicaapi.pje.jus.br/api/v1/comunicacao?siglaTribunal=TJRJ&dataDisponibilizacaoInicio=2026-02-11&dataDisponibilizacaoFim=2026-02-11&pagina=1'
headers = {'User-Agent': 'Mozilla/5.0'}
req = urllib.request.Request(url, headers=headers)
try:
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode('utf-8'))
        print(f\"OK! Count: {data.get('count')}, Items: {len(data.get('items', []))}\")
except Exception as e:
    print(f'ERRO: {e}')
"
else
    echo "App container not found"
fi

echo ""
echo "=== DEPLOY CONCLUÍDO ==="
