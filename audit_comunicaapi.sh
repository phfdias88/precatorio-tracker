#!/bin/bash
# ═══════════════════════════════════════════════════════════
# DEEP DIVE - API comunicaapi.pje.jus.br
# Descobrir TODOS os parâmetros, filtros e campos
# ═══════════════════════════════════════════════════════════

API="https://comunicaapi.pje.jus.br/api/v1/comunicacao"

echo "═══ 1. Resposta default (sem filtro) ==="
curl -s "$API" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(f"Status: {d.get(\"status\")}")
print(f"Message: {d.get(\"message\")}")
print(f"Count: {d.get(\"count\")}")
items = d.get("items", [])
print(f"Items na resposta: {len(items)}")

if items:
    print()
    print("═══ Campos de cada item ═══")
    first = items[0]
    for k in sorted(first.keys()):
        v = first[k]
        if isinstance(v, str):
            print(f"  {k}: str({len(v)}) = {v[:150]}")
        elif isinstance(v, list):
            print(f"  {k}: list({len(v)})")
            if v and isinstance(v[0], dict):
                print(f"    Subfields: {sorted(v[0].keys())}")
        elif isinstance(v, dict):
            print(f"  {k}: dict = {sorted(v.keys())}")
        else:
            print(f"  {k}: {type(v).__name__} = {v}")

    # Salvar primeiro item completo
    with open("/tmp/comunicaapi_item1.json", "w") as f:
        json.dump(first, f, indent=2, ensure_ascii=False)
    print()
    print("Primeiro item salvo em /tmp/comunicaapi_item1.json")
'

echo ""
echo "═══ 2. Filtrar por TJRJ ==="
curl -s "${API}?siglaTribunal=TJRJ" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(f"Count TJRJ: {d.get(\"count\")}")
items = d.get("items", [])
print(f"Items: {len(items)}")
if items:
    first = items[0]
    print(f"Exemplo:")
    print(f"  id: {first.get(\"id\")}")
    print(f"  data_disponibilizacao: {first.get(\"data_disponibilizacao\")}")
    print(f"  tipoComunicacao: {first.get(\"tipoComunicacao\")}")
    print(f"  nomeOrgao: {first.get(\"nomeOrgao\")}")
    texto = first.get("texto", "")
    print(f"  texto ({len(texto)} chars): {texto[:300]}")
    print(f"  ---")

    # Checar se tem número processo
    for k in ["numeroProcesso", "numero_processo", "processo", "npu", "codigoProcesso"]:
        if k in first:
            print(f"  {k}: {first[k]}")

    # Mostrar TODOS os campos
    print(f"  TODOS os campos: {sorted(first.keys())}")
'

echo ""
echo "═══ 3. Filtrar TJRJ + precatório no texto ==="
curl -s "${API}?siglaTribunal=TJRJ&texto=precat%C3%B3rio" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(f"Count TJRJ+precatório: {d.get(\"count\")}")
items = d.get("items", [])
print(f"Items: {len(items)}")
if items:
    for i, item in enumerate(items[:3]):
        texto = item.get("texto", "")
        print(f"\n--- Item {i+1} ---")
        print(f"  id: {item.get(\"id\")}")
        print(f"  data: {item.get(\"data_disponibilizacao\")}")
        print(f"  tipo: {item.get(\"tipoComunicacao\")}")
        print(f"  orgao: {item.get(\"nomeOrgao\")}")
        print(f"  texto ({len(texto)} chars):")
        print(f"  {texto[:500]}")

    # Salvar 3 primeiros com precatório
    with open("/tmp/comunicaapi_precatorios.json", "w") as f:
        json.dump(items[:3], f, indent=2, ensure_ascii=False)
    print()
    print("Primeiros 3 salvos em /tmp/comunicaapi_precatorios.json")
'

echo ""
echo "═══ 4. Testar parâmetros de paginação e filtro ==="

# Testar parâmetros comuns
for param in "pagina=2" "page=2" "offset=10" "limite=5" "size=5" "dataDisponibilizacao=2026-02-09" "data_disponibilizacao=2026-02-09" "dataInicio=2026-02-09&dataFim=2026-02-09"; do
  RESP=$(curl -s "${API}?siglaTribunal=TJRJ&${param}" | python3 -c 'import sys,json; d=json.load(sys.stdin); print(f"count={d.get(\"count\",\"?\")} items={len(d.get(\"items\",[]))}")' 2>/dev/null || echo "error")
  echo "  ?siglaTribunal=TJRJ&$param → $RESP"
done

echo ""
echo "═══ 5. Filtro por tipo de comunicação ==="
curl -s "${API}?siglaTribunal=TJRJ" | python3 -c '
import sys, json
d = json.load(sys.stdin)
items = d.get("items", [])
tipos = {}
for item in items:
    t = item.get("tipoComunicacao", "?")
    tipos[t] = tipos.get(t, 0) + 1
print("Tipos de comunicação TJRJ:")
for t, n in sorted(tipos.items(), key=lambda x: -x[1]):
    print(f"  {t}: {n}")
'

echo ""
echo "═══ 6. Buscar TJRJ + expedição ==="
curl -s "${API}?siglaTribunal=TJRJ&texto=expe%C3%A7a-se" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(f"Count TJRJ+expeça-se: {d.get(\"count\")}")
items = d.get("items", [])
if items:
    item = items[0]
    texto = item.get("texto", "")
    print(f"Primeiro resultado ({len(texto)} chars):")
    print(texto[:600])
    print("...")
    # Salvar
    with open("/tmp/comunicaapi_expecasse.json", "w") as f:
        json.dump(items[:5], f, indent=2, ensure_ascii=False)
    print("Salvos em /tmp/comunicaapi_expecasse.json")
' 2>/dev/null || echo "Falhou"

echo ""
echo "═══ 7. Buscar TJRJ + ofício requisitório ==="
curl -s "${API}?siglaTribunal=TJRJ&texto=of%C3%ADcio%20requisit%C3%B3rio" | python3 -c '
import sys, json
d = json.load(sys.stdin)
print(f"Count TJRJ+ofício requisitório: {d.get(\"count\")}")
items = d.get("items", [])
if items:
    item = items[0]
    texto = item.get("texto", "")
    print(f"Primeiro resultado ({len(texto)} chars):")
    print(texto[:600])
' 2>/dev/null || echo "Falhou"

echo ""
echo "════════════════════════════════"
echo " DEEP DIVE CONCLUÍDO"
echo "════════════════════════════════"
