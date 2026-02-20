#!/usr/bin/env python3
"""
Teste end-to-end do DJEN Crawler v2 (API Comunica - Inteiro Teor).
Executa via API do backend, mostra resultados com texto completo dos despachos.
"""
import json
import sys
import urllib.request
import urllib.parse

BASE = "http://localhost:8000/api/v1"

def api(method, path, data=None, token=None):
    url = BASE + path
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    if method == "POST" and data and "username" in data:
        # form-urlencoded para login
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif data:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    else:
        body = None

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        print(f"  HTTP {e.code}: {e.read().decode()[:500]}")
        return None
    except Exception as e:
        print(f"  ERRO: {e}")
        return None


print("=" * 70)
print(" TESTE DJEN CRAWLER v2 — API Comunica (Inteiro Teor)")
print("=" * 70)

# 1. Login
print("\n[1] Login...")
login = api("POST", "/auth/login", {
    "username": "admin@precatorio.com",
    "password": "admin12345",
})
if not login or "access_token" not in login:
    print("  FALHA no login!")
    sys.exit(1)
token = login["access_token"]
print(f"  OK — token: {token[:20]}...")

# 2. Buscar DJEN para hoje (11/02/2026)
data_teste = "11/02/2026"
print(f"\n[2] Buscando DJEN para {data_teste} (forçar=true)...")
resultado = api("POST", "/diario/buscar-djen", {
    "data": data_teste,
    "forcar": True,
}, token=token)

if not resultado:
    print("  FALHA na busca!")
    sys.exit(1)

print(f"  Status: {resultado.get('status')}")
print(f"  Mensagem: {resultado.get('mensagem')}")
print(f"  Total publicações analisadas: {resultado.get('total_paginas')}")
print(f"  Publicações com match: {resultado.get('paginas_com_match')}")
print(f"  Total detecções: {resultado.get('total_matches')}")

paginas = resultado.get("paginas", [])
print(f"  Resultados retornados: {len(paginas)}")

# 3. Mostrar primeiros 5 resultados com INTEIRO TEOR
print("\n" + "=" * 70)
print(" TOP 5 RESULTADOS (com inteiro teor)")
print("=" * 70)

for i, pag in enumerate(paginas[:5]):
    print(f"\n{'─' * 70}")
    print(f" RESULTADO {i+1} | Prioridade: {pag.get('priority')}")
    print(f"{'─' * 70}")
    print(f"  Processo: {pag.get('numero_processo')}")
    print(f"  Processo (raw): {pag.get('numero_processo_raw')}")
    print(f"  Classe: {pag.get('classe')}")
    print(f"  Órgão: {pag.get('orgao_julgador')}")
    print(f"  Tipo: {pag.get('tipo_comunicacao')} / {pag.get('tipo_documento')}")
    print(f"  Data: {pag.get('data_disponibilizacao')}")
    print(f"  Link: {pag.get('link', 'N/A')}")
    print(f"  Fonte: {pag.get('fonte')}")
    print(f"  ID Comunicação: {pag.get('comunicacao_id')}")

    partes = pag.get("partes", [])
    if partes:
        print(f"  Partes ({len(partes)}):")
        for p in partes[:5]:
            print(f"    • {p}")

    advogados = pag.get("advogados", [])
    if advogados:
        print(f"  Advogados ({len(advogados)}):")
        for a in advogados[:5]:
            print(f"    • {a}")

    matches = pag.get("matches", [])
    print(f"  Matches ({len(matches)}):")
    for m in matches[:5]:
        print(f"    [{m.get('category')}/{m.get('priority')}] {m.get('matched_term')}")
        snippet = m.get("context_snippet", "")
        if snippet:
            print(f"      → {snippet[:120]}...")

    texto = pag.get("texto", "")
    if texto:
        print(f"\n  ╔══ INTEIRO TEOR ({len(texto)} chars) ══╗")
        # Mostrar primeiros 800 chars
        for line in texto[:800].split("\n"):
            print(f"  ║ {line}")
        if len(texto) > 800:
            print(f"  ║ ... [{len(texto) - 800} chars restantes]")
        print(f"  ╚{'═' * 42}╝")
    else:
        print("  [SEM TEXTO - verifique se o report salva texto]")

# 4. Estatísticas gerais
print("\n" + "=" * 70)
print(" ESTATÍSTICAS")
print("=" * 70)

if paginas:
    priorities = {}
    for p in paginas:
        pri = p.get("priority", "?")
        priorities[pri] = priorities.get(pri, 0) + 1
    print(f"  Por prioridade:")
    for pri in ["HIGH", "MEDIUM", "LOW", "NONE"]:
        if pri in priorities:
            print(f"    {pri}: {priorities[pri]}")

    com_texto = sum(1 for p in paginas if p.get("texto"))
    sem_texto = sum(1 for p in paginas if not p.get("texto"))
    print(f"  Com inteiro teor: {com_texto}")
    print(f"  Sem inteiro teor: {sem_texto}")

    com_processo = sum(1 for p in paginas if p.get("numero_processo"))
    print(f"  Com nº processo formatado: {com_processo}")

    com_partes = sum(1 for p in paginas if p.get("partes"))
    print(f"  Com partes identificadas: {com_partes}")

    com_advogados = sum(1 for p in paginas if p.get("advogados"))
    print(f"  Com advogados: {com_advogados}")

    com_link = sum(1 for p in paginas if p.get("link"))
    print(f"  Com link documento: {com_link}")

# 5. Salvar JSON completo para análise
with open("/tmp/djen_v2_resultado.json", "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)
print(f"\n  JSON completo salvo em /tmp/djen_v2_resultado.json")

print("\n" + "=" * 70)
print(" TESTE CONCLUÍDO")
print("=" * 70)
