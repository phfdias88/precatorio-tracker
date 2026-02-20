#!/usr/bin/env python3
import json

with open("/tmp/comunicaapi_precatorio.json") as f:
    items = json.load(f)

for i, item in enumerate(items[:3]):
    print(f"=== ITEM {i+1} ===")
    print(f"  id: {item.get('id')}")
    print(f"  numero_processo: {item.get('numero_processo')}")
    print(f"  mascara: {item.get('numeroprocessocommascara')}")
    print(f"  nomeOrgao: {item.get('nomeOrgao')}")
    print(f"  tipoComunicacao: {item.get('tipoComunicacao')}")
    print(f"  tipoDocumento: {item.get('tipoDocumento')}")
    print(f"  nomeClasse: {item.get('nomeClasse')}")
    print(f"  link: {item.get('link')}")

    dests = item.get("destinatarios", [])
    print(f"  destinatarios ({len(dests)}):")
    for d in dests:
        print(f"    - {d.get('polo')}: {d.get('nome')}")

    advs = item.get("destinatarioadvogados", [])
    print(f"  advogados ({len(advs)}):")
    for a in advs:
        adv = a.get("advogado", {})
        print(f"    - {adv.get('nome')} OAB/{adv.get('uf_oab')}-{adv.get('numero_oab')}")

    texto = item.get("texto", "")
    print(f"  TEXTO ({len(texto)} chars):")
    for line in texto[:800].split("\n"):
        print(f"    {line}")
    print()

# Agora testar paginacao real
print("=" * 60)
print("TESTE: Verificar se pagina funciona")
print("=" * 60)

import urllib.request
import urllib.parse

API = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"

# Pegar pagina 1 e pagina 2 e ver se items sao diferentes
def fetch(url):
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"  ERRO: {e}")
        return None

texto_search = urllib.parse.quote("precatório")
base = f"{API}?siglaTribunal=TJRJ&texto={texto_search}"

d1 = fetch(f"{base}&pagina=1")
d2 = fetch(f"{base}&pagina=2")

if d1 and d2:
    ids1 = [x.get("id") for x in d1.get("items", [])]
    ids2 = [x.get("id") for x in d2.get("items", [])]
    overlap = set(ids1) & set(ids2)
    print(f"  Pagina 1: {len(ids1)} items, first_id={ids1[0] if ids1 else '?'}")
    print(f"  Pagina 2: {len(ids2)} items, first_id={ids2[0] if ids2 else '?'}")
    print(f"  Overlap: {len(overlap)} items")
    if len(overlap) == 0:
        print("  PAGINAÇÃO FUNCIONA com 'pagina'!")
    else:
        print("  PAGINAÇÃO NÃO FUNCIONA - mesmos items")

# Testar tamanhoPagina
d3 = fetch(f"{base}&tamanhoPagina=5")
if d3:
    print(f"  tamanhoPagina=5: {len(d3.get('items', []))} items retornados")

d4 = fetch(f"{base}&tamanhoPagina=200")
if d4:
    print(f"  tamanhoPagina=200: {len(d4.get('items', []))} items retornados")

# Testar data especifica
print()
print("TESTE: Filtrar por data")
d5 = fetch(f"{API}?siglaTribunal=TJRJ&texto={texto_search}&dataDisponibilizacaoInicio=2026-02-11&dataDisponibilizacaoFim=2026-02-11")
if d5:
    print(f"  data=11/02/2026: count={d5.get('count')}, items={len(d5.get('items', []))}")

d6 = fetch(f"{API}?siglaTribunal=TJRJ&texto={texto_search}&dataDisponibilizacaoInicio=2026-02-10&dataDisponibilizacaoFim=2026-02-10")
if d6:
    print(f"  data=10/02/2026: count={d6.get('count')}, items={len(d6.get('items', []))}")

d7 = fetch(f"{API}?siglaTribunal=TJRJ&texto={texto_search}&dataDisponibilizacaoInicio=2026-02-09&dataDisponibilizacaoFim=2026-02-09")
if d7:
    print(f"  data=09/02/2026: count={d7.get('count')}, items={len(d7.get('items', []))}")

# Contar total de paginas para TJRJ precatorio hoje
print()
print("TESTE: Contar total de resultados TJRJ+precatorio hoje")
d8 = fetch(f"{API}?siglaTribunal=TJRJ&texto={texto_search}&dataDisponibilizacaoInicio=2026-02-11&dataDisponibilizacaoFim=2026-02-11")
if d8:
    total = d8.get("count", 0)
    items_per_page = len(d8.get("items", []))
    print(f"  Total count: {total}")
    print(f"  Items por pagina: {items_per_page}")
    if items_per_page > 0:
        pages = (total + items_per_page - 1) // items_per_page
        print(f"  Paginas estimadas: {pages}")
