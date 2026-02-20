#!/bin/bash
set -e

echo "=== Deploy Precatorio ==="

# Copiar .env de producao
cp .env.production .env

# Criar diretorios necessarios
mkdir -p nginx/certbot/conf nginx/certbot/www

# Build e start
echo ">> Building containers..."
docker compose -f docker-compose.prod.yml build --no-cache

echo ">> Starting services..."
docker compose -f docker-compose.prod.yml up -d

echo ">> Waiting for services..."
sleep 10

echo ">> Checking health..."
curl -sf http://localhost/health && echo " OK!" || echo " FAILED"

echo ""
echo "=== Deploy completo! ==="
echo "Acesse: http://$(curl -s ifconfig.me)"
