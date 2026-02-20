#!/bin/bash
# ═══════════════════════════════════════════════════════════
# AUDITORIA COMPLETA — JSON bruto da API DataJud
# Objetivo: Descobrir TODOS os campos disponíveis,
# especialmente inteiro teor e número de processo limpo
# ═══════════════════════════════════════════════════════════

API="https://api-publica.datajud.cnj.jus.br/api_publica_tjrj/_search"
KEY="APIKey cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="

echo "═══════════════════════════════════════════"
echo " AUDITORIA 1: Estrutura completa do JSON"
echo " (1 processo COM expedição de precatório)"
echo "═══════════════════════════════════════════"

# Query 1: Buscar 1 processo com movimento de expedição - SEM filtro de _source
# para ver TODOS os campos disponíveis
curl -s -X POST "$API" \
  -H "Authorization: $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "size": 1,
    "query": {
      "bool": {
        "must": [
          {"range": {"@timestamp": {"gte": "2026-02-09", "lte": "2026-02-10"}}}
        ],
        "should": [
          {"match_phrase": {"movimentos.nome": "Expedição de precatório"}},
          {"match_phrase": {"movimentos.nome": "precatório/rpv"}}
        ],
        "minimum_should_match": 1
      }
    },
    "sort": [{"@timestamp": {"order": "desc"}}]
  }' > /tmp/audit_full_1.json

echo "Salvo em /tmp/audit_full_1.json"
echo ""

python3 << 'PYEOF'
import json

with open("/tmp/audit_full_1.json") as f:
    data = json.load(f)

hits = data.get("hits", {}).get("hits", [])
if not hits:
    print("NENHUM HIT ENCONTRADO!")
    exit()

hit = hits[0]
source = hit.get("_source", {})

print("=" * 60)
print("CAMPOS TOP-LEVEL do _source:")
print("=" * 60)
for key in sorted(source.keys()):
    val = source[key]
    tipo = type(val).__name__
    if isinstance(val, str):
        preview = val[:100]
    elif isinstance(val, list):
        preview = f"list[{len(val)}]"
    elif isinstance(val, dict):
        preview = f"dict{list(val.keys())}"
    else:
        preview = str(val)[:100]
    print(f"  {key}: ({tipo}) {preview}")

print()
print("=" * 60)
print("CAMPO: numeroProcesso")
print("=" * 60)
np = source.get("numeroProcesso", "N/A")
print(f"  Valor: {np}")
print(f"  Tipo: {type(np).__name__}")
print(f"  Tamanho: {len(str(np))}")

# Checar variações do número do processo
for field in ["numero", "nr_processo", "processo_vinculado", "processo", "npu",
              "numero_processo", "numero_unico", "processoVinculado", "id_processo",
              "codigoProcesso", "siglaTribunal"]:
    if field in source:
        print(f"  CAMPO ALTERNATIVO: {field} = {source[field]}")

print()
print("=" * 60)
print("CAMPO: classe")
print("=" * 60)
print(json.dumps(source.get("classe", {}), indent=2, ensure_ascii=False))

print()
print("=" * 60)
print("CAMPO: orgaoJulgador")
print("=" * 60)
print(json.dumps(source.get("orgaoJulgador", {}), indent=2, ensure_ascii=False))

print()
print("=" * 60)
print("CAMPO: assuntos")
print("=" * 60)
assuntos = source.get("assuntos", [])
for a in assuntos[:5]:
    print(f"  {json.dumps(a, ensure_ascii=False)}")

print()
print("=" * 60)
print("MOVIMENTOS (todos):")
print("=" * 60)
movs = source.get("movimentos", [])
print(f"Total: {len(movs)} movimentos")
for i, m in enumerate(movs):
    nome = m.get("nome", "?")
    data = m.get("dataHora", "?")
    complementos = m.get("complementosTabelados", [])
    print(f"\n  [{i}] {data} — {nome}")
    if complementos:
        for c in complementos:
            if isinstance(c, dict):
                print(f"      complemento: {json.dumps(c, ensure_ascii=False)}")
    # Verificar se há campo de "conteudo", "texto", "inteiro_teor" etc
    for key in m.keys():
        if key not in ("nome", "dataHora", "complementosTabelados", "codigo"):
            print(f"      CAMPO EXTRA: {key} = {str(m[key])[:200]}")

print()
print("=" * 60)
print("TODOS OS CAMPOS NÃO-PADRÃO:")
print("=" * 60)
standard = {"numeroProcesso", "classe", "orgaoJulgador", "assuntos", "movimentos",
            "dataAjuizamento", "grau", "@timestamp", "dataHoraUltimaAtualizacao",
            "tribunal", "formato", "sistema"}
for key in sorted(source.keys()):
    if key not in standard:
        val = source[key]
        print(f"  {key}: {json.dumps(val, ensure_ascii=False)[:300]}")

# Salvar JSON completo formatado
with open("/tmp/audit_source_formatted.json", "w") as f:
    json.dump(source, f, indent=2, ensure_ascii=False)
print()
print("JSON completo formatado salvo em /tmp/audit_source_formatted.json")
PYEOF

echo ""
echo "═══════════════════════════════════════════"
echo " AUDITORIA 2: Buscar campos de 'conteudo'"
echo " ou 'inteiro teor' no Elasticsearch mapping"
echo "═══════════════════════════════════════════"

# Tentar obter o mapping do índice
curl -s -X GET "https://api-publica.datajud.cnj.jus.br/api_publica_tjrj/_mapping" \
  -H "Authorization: $KEY" \
  -H "Content-Type: application/json" > /tmp/audit_mapping.json 2>&1

python3 << 'PYEOF2'
import json

try:
    with open("/tmp/audit_mapping.json") as f:
        data = json.load(f)

    # Flatten the mapping to find all field names
    def extract_fields(obj, prefix=""):
        fields = []
        if isinstance(obj, dict):
            if "properties" in obj:
                for name, prop in obj["properties"].items():
                    full = f"{prefix}.{name}" if prefix else name
                    fields.append(full)
                    fields.extend(extract_fields(prop, full))
            if "fields" in obj:
                for name, prop in obj["fields"].items():
                    full = f"{prefix}.{name}" if prefix else name
                    fields.append(full)
        return fields

    fields = extract_fields(data)
    if not fields:
        # Try to navigate into the index
        for idx_name, idx_data in data.items():
            if isinstance(idx_data, dict) and "mappings" in idx_data:
                fields = extract_fields(idx_data["mappings"])
                break

    print(f"Total campos no mapping: {len(fields)}")
    print()

    # Campos interessantes
    interesting = [f for f in fields if any(k in f.lower() for k in
        ["conteudo", "teor", "texto", "corpo", "despacho", "decisao", "documento",
         "numero", "processo", "link", "url", "pdf", "html", "content", "body",
         "publicacao", "diario"])]

    if interesting:
        print("CAMPOS INTERESSANTES:")
        for f in sorted(interesting):
            print(f"  {f}")
    else:
        print("Nenhum campo interessante encontrado no mapping")

    print()
    print("TODOS OS CAMPOS:")
    for f in sorted(fields):
        print(f"  {f}")

except Exception as e:
    print(f"Erro ao ler mapping: {e}")
    # Tentar mostrar o raw
    with open("/tmp/audit_mapping.json") as f:
        content = f.read()[:2000]
    print(f"Raw response: {content}")
PYEOF2

echo ""
echo "═══════════════════════════════════════════"
echo " AUDITORIA 3: 3 processos diferentes para"
echo " comparar formatos de numeroProcesso"
echo "═══════════════════════════════════════════"

curl -s -X POST "$API" \
  -H "Authorization: $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "size": 5,
    "query": {
      "bool": {
        "must": [
          {"range": {"@timestamp": {"gte": "2026-02-09", "lte": "2026-02-10"}}}
        ],
        "should": [
          {"match_phrase": {"movimentos.nome": "Expedição de precatório"}},
          {"match_phrase": {"movimentos.nome": "precatório/rpv"}}
        ],
        "minimum_should_match": 1
      }
    },
    "_source": ["numeroProcesso", "classe.nome", "classe.codigo", "orgaoJulgador.nome", "grau", "formato", "sistema"],
    "sort": [{"@timestamp": {"order": "desc"}}]
  }' | python3 -c '
import sys, json
data = json.load(sys.stdin)
hits = data.get("hits",{}).get("hits",[])
for i, h in enumerate(hits):
    s = h.get("_source",{})
    npu = s.get("numeroProcesso","?")
    classe = s.get("classe",{})
    if isinstance(classe, dict):
        classe_nome = classe.get("nome","?")
    else:
        classe_nome = str(classe)
    orgao = s.get("orgaoJulgador",{})
    if isinstance(orgao, dict):
        orgao_nome = orgao.get("nome","?")
    else:
        orgao_nome = str(orgao)
    grau = s.get("grau","?")
    fmt = s.get("formato",{})
    sistema = s.get("sistema",{})
    print(f"[{i+1}] NPU: {npu}")
    print(f"    Classe: {classe_nome}")
    print(f"    Órgão: {orgao_nome}")
    print(f"    Grau: {grau}")
    print(f"    Formato: {json.dumps(fmt, ensure_ascii=False)}")
    print(f"    Sistema: {json.dumps(sistema, ensure_ascii=False)}")
    print()
'

echo ""
echo "═══════════════════════════════════════════"
echo " AUDITORIA 4: Checar API DJEN (comunica)"
echo " e API DataJud separadamente"
echo "═══════════════════════════════════════════"

# Testar endpoint alternativo do DataJud
echo "--- Teste endpoint com _source completo (sem filtro) ---"
curl -s -X POST "$API" \
  -H "Authorization: $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "size": 1,
    "query": {
      "bool": {
        "must": [
          {"range": {"@timestamp": {"gte": "2026-02-09", "lte": "2026-02-10"}}},
          {"match_phrase": {"movimentos.nome": "Expedição de precatório"}}
        ]
      }
    }
  }' | python3 -c '
import sys, json
data = json.load(sys.stdin)
hits = data.get("hits",{}).get("hits",[])
if hits:
    source = hits[0]["_source"]
    # Save full source
    with open("/tmp/audit_full_source.json", "w") as f:
        json.dump(source, f, indent=2, ensure_ascii=False)
    print(f"Total campos: {len(source.keys())}")
    print(f"Campos: {sorted(source.keys())}")

    # Deep inspect each field type
    for k in sorted(source.keys()):
        v = source[k]
        if isinstance(v, str):
            print(f"  {k} (str[{len(v)}]): {v[:150]}")
        elif isinstance(v, list):
            print(f"  {k} (list[{len(v)}]):")
            if v and isinstance(v[0], dict):
                print(f"    Keys do primeiro: {list(v[0].keys())}")
        elif isinstance(v, dict):
            print(f"  {k} (dict): {list(v.keys())}")
        else:
            print(f"  {k} ({type(v).__name__}): {v}")

    print()
    print("Full JSON salvo em /tmp/audit_full_source.json")
'

echo ""
echo "═══════════════════════════════════════════"
echo " AUDITORIA 5: Checar se comunica.pje.jus.br"
echo " tem API diferente do DataJud"
echo "═══════════════════════════════════════════"

# O DJEN (Diário de Justiça Eletrônico Nacional) é publicado em comunica.pje.jus.br
# Vamos checar se há API pública
echo "--- comunica.pje.jus.br ---"
curl -s -o /dev/null -w "HTTP %{http_code}" "https://comunica.pje.jus.br/" --max-time 10
echo ""

# Tentar API conhecida do comunica
echo "--- API consulta ---"
curl -s -o /dev/null -w "HTTP %{http_code}" "https://comunica.pje.jus.br/api/" --max-time 10
echo ""

# Checar se há swagger/docs
echo "--- Swagger/docs ---"
curl -s -o /dev/null -w "HTTP %{http_code}" "https://comunica.pje.jus.br/swagger-ui.html" --max-time 10
echo ""
curl -s -o /dev/null -w "HTTP %{http_code}" "https://comunica.pje.jus.br/api/swagger-ui.html" --max-time 10
echo ""

echo ""
echo "════════════════════════════════"
echo " AUDITORIA CONCLUÍDA"
echo "════════════════════════════════"
