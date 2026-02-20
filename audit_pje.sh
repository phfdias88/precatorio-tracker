#!/bin/bash
# ═══════════════════════════════════════════════════════════
# AUDITORIA PJe TJRJ - Consulta Pública e DJEN
# Investigar como acessar inteiro teor dos despachos
# ═══════════════════════════════════════════════════════════

echo "═══ 1. PJe TJRJ - Consulta Pública ==="

# Consulta pública do PJe TJRJ 1º grau
echo "--- PJe TJRJ 1g ConsultaPublica ---"
curl -s -o /dev/null -w "HTTP %{http_code}\n" "https://tjrj.pje.jus.br/1g/ConsultaPublica/listView.seam" --max-time 10

# Consulta de documentos
echo "--- PJe TJRJ 1g ConsultaDocumento ---"
curl -s -o /dev/null -w "HTTP %{http_code}\n" "https://tjrj.pje.jus.br/1g/Processo/ConsultaDocumento/listView.seam" --max-time 10

# Tentar buscar um processo pelo número que encontramos
NPU="08018940620248190010"
NPU_FMT="0801894-06.2024.8.19.0010"
echo ""
echo "═══ 2. Consultar processo $NPU_FMT no PJe TJRJ ==="

# Tentar API REST do PJe
echo "--- API REST PJe (consulta processo) ---"
curl -s -o /dev/null -w "HTTP %{http_code}\n" "https://tjrj.pje.jus.br/1g/api/processos/$NPU" --max-time 10

# Tentar MNI (Modelo Nacional de Interoperabilidade)
echo "--- MNI TJRJ ---"
curl -s -o /dev/null -w "HTTP %{http_code}\n" "https://tjrj.pje.jus.br/1g/intercomunicacao/consultarProcesso.seam?num_processo=$NPU" --max-time 10

echo ""
echo "═══ 3. API Comunica - Swagger/docs ==="

# Vários paths possíveis
for path in "/" "/api" "/api/v1" "/api/v1/comunicacao" "/v2/api-docs" "/v3/api-docs" "/swagger-ui/" "/swagger-resources" "/actuator"; do
  CODE=$(curl -s -o /tmp/comunica_resp.txt -w "%{http_code}" "https://comunicaapi.pje.jus.br${path}" --max-time 10 2>/dev/null)
  SIZE=$(wc -c < /tmp/comunica_resp.txt 2>/dev/null || echo 0)
  echo "  $path → HTTP $CODE (${SIZE}B)"
  if [ "$CODE" = "200" ] && [ "$SIZE" -gt 100 ]; then
    echo "    Preview: $(head -c 300 /tmp/comunica_resp.txt)"
    echo ""
  fi
done

echo ""
echo "═══ 4. Consulta DJEN web (comunica.pje.jus.br) ==="

# Tentar acessar busca de diário
for path in "/api" "/api/diario" "/api/v1/diario" "/diario" "/consulta" "/pesquisa" "/api/publicacao"; do
  CODE=$(curl -s -o /tmp/comunica_resp.txt -w "%{http_code}" "https://comunica.pje.jus.br${path}" --max-time 10 2>/dev/null)
  SIZE=$(wc -c < /tmp/comunica_resp.txt 2>/dev/null || echo 0)
  echo "  $path → HTTP $CODE (${SIZE}B)"
  if [ "$CODE" = "200" ] && [ "$SIZE" -gt 100 ] && [ "$SIZE" -lt 5000 ]; then
    echo "    Preview: $(head -c 300 /tmp/comunica_resp.txt)"
    echo ""
  fi
done

echo ""
echo "═══ 5. ESCAVADOR / JusBrasil - Exemplo de inteiro teor DJEN ==="

# O Escavador tem acesso ao DJEN, vamos ver como eles acessam
echo "--- Escavador DJEN TJRJ ---"
curl -s -o /dev/null -w "HTTP %{http_code}\n" "https://www.escavador.com/diarios/DJRJ/diario-de-justica-eletronico-nacional-(djen)" --max-time 10

echo ""
echo "═══ 6. DataJud - Verificar se existe campo 'textoDespacho' via query específica ==="

API="https://api-publica.datajud.cnj.jus.br/api_publica_tjrj/_search"
KEY="APIKey cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="

# Buscar com _source wildcard para ver absolutamente todos os campos
curl -s -X POST "$API" \
  -H "Authorization: $KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "size": 1,
    "query": {
      "bool": {
        "must": [
          {"match_phrase": {"movimentos.nome": "Expedição de precatório"}}
        ]
      }
    },
    "_source": true
  }' | python3 -c '
import sys, json

data = json.load(sys.stdin)
hits = data.get("hits",{}).get("hits",[])
if hits:
    source = hits[0]["_source"]
    print("Todos os campos do _source:")
    for k in sorted(source.keys()):
        v = source[k]
        if isinstance(v, str):
            print(f"  {k}: str({len(v)}) = {v[:100]}")
        elif isinstance(v, list):
            print(f"  {k}: list({len(v)})")
            if v and isinstance(v[0], dict):
                print(f"    Subfields: {sorted(v[0].keys())}")
                # Check ALL subfields in ALL items
                all_keys = set()
                for item in v:
                    if isinstance(item, dict):
                        all_keys.update(item.keys())
                if all_keys != set(v[0].keys()):
                    print(f"    ALL unique subfields across items: {sorted(all_keys)}")
        elif isinstance(v, dict):
            print(f"  {k}: dict = {sorted(v.keys())}")
        else:
            print(f"  {k}: {type(v).__name__} = {v}")
'

echo ""
echo "═══ 7. Formato do número do processo ==="
echo "Testando conversão NPU..."
python3 << 'PYEOF'
import re

# Números que vieram da API
npus = [
    "08018940620248190010",
    "08008947320248190073",
    "08033251920248190061",
    "08204626020258190002",
    "08232201220258190002",
]

# Padrão CNJ: NNNNNNN-DD.AAAA.J.TR.OOOO
# Onde:
#   NNNNNNN = 7 dígitos sequenciais
#   DD = 2 dígitos verificadores
#   AAAA = ano
#   J = 1 dígito justiça
#   TR = 2 dígitos tribunal
#   OOOO = 4 dígitos origem

for npu in npus:
    if len(npu) == 20:
        formatted = f"{npu[0:7]}-{npu[7:9]}.{npu[9:13]}.{npu[13]}.{npu[14:16]}.{npu[16:20]}"
        print(f"  Raw: {npu}")
        print(f"  CNJ: {formatted}")
        print()
    else:
        print(f"  Raw: {npu} (len={len(npu)}) - FORMATO INESPERADO")
PYEOF

echo ""
echo "═══ 8. Testar consulta pública PJe com processo formatado ==="
NPU_FMT="0801894-06.2024.8.19.0010"
echo "Processo: $NPU_FMT"

# Tentar a consulta pública do PJe TJRJ
echo "--- GET consulta pública ---"
curl -s -L -o /tmp/pje_consulta.html -w "HTTP %{http_code} (size: %{size_download})\n" \
  "https://tjrj.pje.jus.br/1g/ConsultaPublica/DetalheProcessoConsultaPublica/listView.seam?ca=$NPU_FMT" --max-time 15

echo "--- HTML preview ---"
python3 -c "
with open('/tmp/pje_consulta.html','r',errors='replace') as f:
    content = f.read()
print(f'Tamanho: {len(content)} chars')
# Buscar links para documentos
import re
links = re.findall(r'href=\"([^\"]*(?:documento|despacho|inteiro|teor|decisao)[^\"]*)\"', content, re.I)
print(f'Links de documentos: {links[:5]}')
# Buscar forms
forms = re.findall(r'<form[^>]*action=\"([^\"]*)', content, re.I)
print(f'Forms: {forms[:3]}')
# Buscar title
title = re.findall(r'<title>([^<]*)</title>', content, re.I)
print(f'Title: {title[:1]}')
"

rm -f /tmp/comunica_resp.txt /tmp/pje_consulta.html
echo ""
echo "════════════════════════════════"
echo " AUDITORIA PJe CONCLUÍDA"
echo "════════════════════════════════"
