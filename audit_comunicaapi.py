#!/usr/bin/env python3
"""
Deep dive na API comunicaapi.pje.jus.br
Investigar campos, filtros, e inteiro teor
"""

import json
import urllib.request
import urllib.parse
import urllib.error
import sys

API = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"


def fetch(url):
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:
        print(f"  ERRO: {e}")
        return None


def section(title):
    print()
    print("=" * 60)
    print(f" {title}")
    print("=" * 60)


# ── 1. Default (sem filtro) ──
section("1. RESPOSTA DEFAULT (sem filtro)")
data = fetch(API)
if data:
    print(f"  status: {data.get('status')}")
    print(f"  message: {data.get('message')}")
    print(f"  count: {data.get('count')}")
    items = data.get("items", [])
    print(f"  items: {len(items)}")

    if items:
        first = items[0]
        print()
        print("  CAMPOS DO ITEM:")
        for k in sorted(first.keys()):
            v = first[k]
            if isinstance(v, str):
                display = v[:200].replace("\n", " ")
                print(f"    {k}: str({len(v)}) = {display}")
            elif isinstance(v, list):
                print(f"    {k}: list({len(v)})")
            elif isinstance(v, dict):
                print(f"    {k}: dict = {sorted(v.keys())}")
            elif v is None:
                print(f"    {k}: null")
            else:
                print(f"    {k}: {type(v).__name__} = {v}")

        # Save full item
        with open("/tmp/comunicaapi_item_full.json", "w") as f:
            json.dump(first, f, indent=2, ensure_ascii=False)
        print()
        print("  Salvo em /tmp/comunicaapi_item_full.json")


# ── 2. Filtrar TJRJ ──
section("2. FILTRAR POR TJRJ")
data = fetch(f"{API}?siglaTribunal=TJRJ")
if data:
    print(f"  count: {data.get('count')}")
    items = data.get("items", [])
    print(f"  items: {len(items)}")

    if items:
        first = items[0]
        print()
        print("  CAMPOS DO ITEM TJRJ:")
        for k in sorted(first.keys()):
            v = first[k]
            if isinstance(v, str):
                display = v[:200].replace("\n", " ")
                print(f"    {k}: str({len(v)}) = {display}")
            else:
                print(f"    {k}: {type(v).__name__} = {str(v)[:100]}")

        # Save
        with open("/tmp/comunicaapi_tjrj.json", "w") as f:
            json.dump(items[:5], f, indent=2, ensure_ascii=False)

        # Tipos de comunicação
        tipos = {}
        for item in items:
            t = item.get("tipoComunicacao", "?")
            tipos[t] = tipos.get(t, 0) + 1
        print()
        print("  TIPOS DE COMUNICAÇÃO TJRJ:")
        for t, n in sorted(tipos.items(), key=lambda x: -x[1]):
            print(f"    {t}: {n}")


# ── 3. Buscar "precatório" no texto ──
section("3. BUSCAR 'precatório' NO TEXTO (TJRJ)")
encoded = urllib.parse.quote("precatório")
data = fetch(f"{API}?siglaTribunal=TJRJ&texto={encoded}")
if data:
    print(f"  count: {data.get('count')}")
    items = data.get("items", [])
    print(f"  items: {len(items)}")

    for i, item in enumerate(items[:3]):
        texto = item.get("texto", "")
        print(f"\n  --- Item {i+1} ---")
        print(f"  id: {item.get('id')}")
        print(f"  data: {item.get('data_disponibilizacao')}")
        print(f"  tipo: {item.get('tipoComunicacao')}")
        print(f"  orgao: {item.get('nomeOrgao')}")
        print(f"  texto ({len(texto)} chars):")
        # Print first 500 chars preserving newlines
        for line in texto[:500].split("\n"):
            print(f"    {line}")

    if items:
        with open("/tmp/comunicaapi_precatorio.json", "w") as f:
            json.dump(items[:5], f, indent=2, ensure_ascii=False)
        print("\n  Salvo em /tmp/comunicaapi_precatorio.json")


# ── 4. Buscar "expeça-se" no texto ──
section("4. BUSCAR 'expeça-se' NO TEXTO (TJRJ)")
encoded = urllib.parse.quote("expeça-se")
data = fetch(f"{API}?siglaTribunal=TJRJ&texto={encoded}")
if data:
    print(f"  count: {data.get('count')}")
    items = data.get("items", [])
    print(f"  items: {len(items)}")

    for i, item in enumerate(items[:2]):
        texto = item.get("texto", "")
        print(f"\n  --- Item {i+1} ---")
        print(f"  id: {item.get('id')}")
        print(f"  data: {item.get('data_disponibilizacao')}")
        print(f"  tipo: {item.get('tipoComunicacao')}")
        print(f"  orgao: {item.get('nomeOrgao')}")
        print(f"  TEXTO COMPLETO ({len(texto)} chars):")
        for line in texto[:1000].split("\n"):
            print(f"    {line}")

    if items:
        with open("/tmp/comunicaapi_expecasse.json", "w") as f:
            json.dump(items[:5], f, indent=2, ensure_ascii=False)
        print("\n  Salvo em /tmp/comunicaapi_expecasse.json")


# ── 5. Buscar "ofício requisitório" ──
section("5. BUSCAR 'ofício requisitório' NO TEXTO (TJRJ)")
encoded = urllib.parse.quote("ofício requisitório")
data = fetch(f"{API}?siglaTribunal=TJRJ&texto={encoded}")
if data:
    print(f"  count: {data.get('count')}")
    items = data.get("items", [])
    if items:
        item = items[0]
        texto = item.get("texto", "")
        print(f"  Primeiro ({len(texto)} chars):")
        for line in texto[:800].split("\n"):
            print(f"    {line}")

        with open("/tmp/comunicaapi_oficio.json", "w") as f:
            json.dump(items[:5], f, indent=2, ensure_ascii=False)


# ── 6. Parâmetros de paginação ──
section("6. TESTAR PARÂMETROS")
params_to_test = [
    "pagina=2",
    "page=2",
    "numeroPagina=2",
    "tamanhoPagina=5",
    "limite=5",
    "dataDisponibilizacaoInicio=2026-02-09&dataDisponibilizacaoFim=2026-02-09",
    "dataInicio=2026-02-09&dataFim=2026-02-09",
    "numeroProcesso=08018940620248190010",
    "tipoComunicacao=Diário",
]
for param in params_to_test:
    data = fetch(f"{API}?siglaTribunal=TJRJ&{param}")
    if data:
        count = data.get("count", "?")
        items_len = len(data.get("items", []))
        print(f"  ?{param} → count={count}, items={items_len}")
    else:
        print(f"  ?{param} → FALHOU")


# ── 7. Número do processo - formatar ──
section("7. NÚMERO DO PROCESSO - FORMATAÇÃO")
# O DataJud devolve: 08018940620248190010 (20 dígitos sem formatação)
# Padrão CNJ: NNNNNNN-DD.AAAA.J.TR.OOOO
test_npus = [
    "08018940620248190010",
    "08008947320248190073",
    "08033251920248190061",
]
for npu in test_npus:
    if len(npu) == 20:
        fmt = f"{npu[0:7]}-{npu[7:9]}.{npu[9:13]}.{npu[13]}.{npu[14:16]}.{npu[16:20]}"
        print(f"  {npu} → {fmt}")


section("AUDITORIA CONCLUÍDA")
print("  Arquivos salvos em /tmp/comunicaapi_*.json")
print("  Use: cat /tmp/comunicaapi_precatorio.json | python3 -m json.tool")
