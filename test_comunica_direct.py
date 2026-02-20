#!/usr/bin/env python3
"""Teste direto da API Comunica do host e de dentro do container."""
import json
import urllib.request

url = "https://comunicaapi.pje.jus.br/api/v1/comunicacao?siglaTribunal=TJRJ&texto=precat%C3%B3rio&dataDisponibilizacaoInicio=2026-02-11&dataDisponibilizacaoFim=2026-02-11"

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

print("Testando API Comunica...")
print(f"URL: {url[:80]}...")

try:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        print(f"Status: {data.get('status')}")
        print(f"Count: {data.get('count')}")
        items = data.get("items", [])
        print(f"Items: {len(items)}")
        if items:
            print(f"Primeiro: id={items[0].get('id')}, processo={items[0].get('numeroprocessocommascara')}")
            texto = items[0].get("texto", "")
            print(f"Texto ({len(texto)} chars): {texto[:200]}")
except urllib.error.HTTPError as e:
    print(f"HTTP {e.code}")
    print(e.read().decode()[:500])
except Exception as e:
    print(f"ERRO: {e}")
