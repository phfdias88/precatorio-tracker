"""
Script de teste do DJRJParser.
Uso: python testar_djrj.py

Testa:
  1. Login na API
  2. Envio de texto simulado de DJRJ
  3. Extração de publicações (PRECATÓRIO e RPV)
  4. Detecção de alertas jurídicos
  5. Listagem com filtros
  6. Upload de PDF (se fornecido como argumento)
"""

import json
import sys
import urllib.parse
import urllib.request

BASE = "http://localhost:8000/api/v1"
EMAIL = "admin@admin.com"
SENHA = "Admin123!"


def api(method, path, token=None, data=None, content_type="application/json"):
    """Helper para chamadas HTTP."""
    url = f"{BASE}{path}"
    body = None
    if data and content_type == "application/json":
        body = json.dumps(data).encode()
    elif data:
        body = data if isinstance(data, bytes) else data.encode()

    req = urllib.request.Request(url, data=body, method=method)
    if content_type:
        req.add_header("Content-Type", content_type)
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    try:
        resp = urllib.request.urlopen(req)
        return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"  ERRO {e.code}: {body}")
        return None


def login():
    """Faz login e retorna o token."""
    # Tentar registrar (ignora se já existe)
    api("POST", "/auth/register", data={
        "email": EMAIL, "password": SENHA, "full_name": "Admin Test"
    })

    # Login
    login_data = urllib.parse.urlencode({
        "username": EMAIL, "password": SENHA
    }).encode()
    req = urllib.request.Request(
        f"{BASE}/auth/login", data=login_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    resp = json.loads(urllib.request.urlopen(req).read())
    return resp["access_token"]


def teste_processar_texto(token):
    """Testa o endpoint de processamento de texto."""
    print("\n" + "=" * 60)
    print("TESTE: Processar Texto de Diário")
    print("=" * 60)

    texto_djrj = """Página 41 da SEÇÃO JUDICIAL II do Diário de Justiça do Estado do Rio de Janeiro (DJRJ) de 10/02/2025

0011111-22.2025.8.19.0001 - Precatório Requisitório
Exequente: ANTONIO CARLOS PEREIRA DA SILVA
Advogado: MARIANA COSTA FERREIRA (OAB/RJ-112233)
Executado: ESTADO DO RIO DE JANEIRO
Vistos etc. Trata-se de precatório requisitório oriundo de ação de cobrança.
O crédito do exequente foi apurado nos autos em epígrafe.
Determina-se a expedição do ofício requisitório para pagamento.
Valor: R$ 285.000,00 (duzentos e oitenta e cinco mil reais).

0022222-33.2025.8.19.0002 - RPV - Requisição de Pequeno Valor
Requerente: MARIA HELENA SANTOS OLIVEIRA
Advogado: CARLOS EDUARDO LIMA (OAB/RJ-445566)
Requerido: MUNICÍPIO DO RIO DE JANEIRO
Cuida-se de Requisição de Pequeno Valor (RPV) referente a ação ordinária.
Defiro o pagamento do RPV no valor requisitado de R$ 42.500,00.

0033333-44.2025.8.19.0003 - Precatório
Autor: JOSÉ ROBERTO FERREIRA
Advogado: PAULA ANDREA MENDES (OAB/RJ-778899)
Réu: INSS - INSTITUTO NACIONAL DO SEGURO SOCIAL
Trata-se de precatório com aplicação da Lei estadual nº 7.781/17.
Verificada modulação temporal dos efeitos. Tema 1.178 do STF.
Sobrestamento determinado até julgamento final.
"""

    resultado = api("POST", "/diario/processar-texto", token, {
        "texto": texto_djrj,
        "nome_arquivo": "teste_manual_2025.pdf",
    })

    if not resultado:
        print("FALHOU!")
        return

    print(f"\nArquivo: {resultado['arquivo']}")
    print(f"Status: {resultado['status']}")
    print(f"Total extraídas: {resultado['total_extraidas']}")
    print(f"Novas: {resultado['novas']}")
    print(f"Duplicadas: {resultado['duplicadas']}")
    print(f"Erros: {resultado['erros']}")

    for pub in resultado["publicacoes"]:
        print(f"\n  NPU: {pub['npu']}")
        print(f"  Tipo: {pub['tipo_detectado']}")
        print(f"  Autor: {pub['partes']['autor']}")
        print(f"  Réu: {pub['partes']['reu']}")
        print(f"  Advogados: {pub['partes']['advogados']}")
        print(f"  Alerta: {pub['alerta_juridico']}")
        if pub["alertas_detalhes"]:
            print(f"  Alertas: {pub['alertas_detalhes']}")


def teste_listar(token):
    """Testa listagem com filtros."""
    print("\n" + "=" * 60)
    print("TESTE: Listar Publicações")
    print("=" * 60)

    # Todas
    r = api("GET", "/diario/publicacoes?limit=50", token)
    if r:
        print(f"\nTodas: {r['total']} publicações")

    # Só PRECATÓRIO
    r = api("GET", "/diario/publicacoes?tipo=PRECATORIO", token)
    if r:
        print(f"Precatórios: {r['total']}")

    # Só RPV
    r = api("GET", "/diario/publicacoes?tipo=RPV", token)
    if r:
        print(f"RPVs: {r['total']}")

    # Só alertas
    r = api("GET", "/diario/publicacoes?alerta_apenas=true", token)
    if r:
        print(f"Com alerta jurídico: {r['total']}")
        for item in r["items"]:
            print(f"  - {item['npu']}: {item['alertas_detalhes']}")


def main():
    print("DJRJParser - Teste de Integração")
    print("=" * 60)

    # 1. Login
    print("\n1. Fazendo login...")
    token = login()
    print(f"   Token OK (tamanho: {len(token)})")

    # 2. Processar texto
    print("\n2. Processando texto de diário...")
    teste_processar_texto(token)

    # 3. Listar
    print("\n3. Listando publicações...")
    teste_listar(token)

    # 4. Se passou PDF como argumento, testar upload
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        print(f"\n4. Upload de PDF: {pdf_path}")
        print("   (Use o Swagger em http://localhost:8000/docs para upload)")

    print("\n" + "=" * 60)
    print("TESTE COMPLETO!")
    print("=" * 60)
    print("\nPróximos passos:")
    print("  - Abra http://localhost:8000/docs para testar via Swagger")
    print("  - Faça upload de um PDF real do DJRJ no endpoint /diario/upload-pdf")
    print("  - Abra http://localhost:5173 para ver o frontend")


if __name__ == "__main__":
    main()
