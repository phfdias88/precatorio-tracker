"""
DJENCrawler – Busca publicações do DJEN (Diário de Justiça Eletrônico Nacional)
via API pública comunica.pje.jus.br com INTEIRO TEOR dos despachos judiciais.

SHIFT LEFT: Captura despachos no momento em que o juiz ordena a expedição
do precatório/RPV — antes do precatório ser formado.

─────────────────────────────────────────────────────────────
FONTE DE DADOS (v2 — API Comunica):
  - URL: https://comunicaapi.pje.jus.br/api/v1/comunicacao
  - PÚBLICA (sem autenticação)
  - Retorna INTEIRO TEOR do despacho judicial no campo `texto`
  - Dados disponíveis NO MESMO DIA da publicação
  - Busca server-side por texto (ex: ?texto=precatório)
  - Paginação: ?pagina=N (100 items/página)
  - Filtro por data: ?dataDisponibilizacaoInicio=X&dataDisponibilizacaoFim=X
  - Filtro por tribunal: ?siglaTribunal=TJRJ
  - Inclui: número processo (limpo + formatado CNJ), partes, advogados, órgão
─────────────────────────────────────────────────────────────

ESTRATÉGIA DE BUSCA:
  1. Query "precatório" → pega despachos mencionando precatório
  2. Query "ofício requisitório" → pega despachos de expedição de ofício
  3. Query "expeça-se" → pega ordens judiciais de expedição
  4. Deduplica por id da comunicação
  5. Roda KeywordMatcher no INTEIRO TEOR de cada publicação
  6. Classifica por prioridade (HIGH/MEDIUM/LOW)
"""

import asyncio
import json
import logging
import urllib.parse
from datetime import datetime

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.diario_download import DiarioDownload
from app.services.keywords.matcher import KeywordMatcher, RELEVANT_CATEGORIES

logger = logging.getLogger(__name__)

# ─── API Comunica PJe ─────────────────────────────────────────────────────────
COMUNICA_API = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"
ITEMS_PER_PAGE = 100  # fixo pela API, não configurável
MAX_RETRIES = 3
RETRY_BACKOFF = 2

# Headers HTTP — a API Comunica é protegida por WAF (CloudFront)
# que bloqueia requests sem User-Agent de navegador
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

# Termos de busca server-side — a API filtra por `texto` CONTAINS
# Cada termo gera uma query separada, resultados são deduplicados
SEARCH_TERMS = [
    "precatório",
    "ofício requisitório",
    "expeça-se",
    "RPV",
]

# Máximo de páginas por termo de busca (segurança contra loops infinitos)
MAX_PAGES_PER_TERM = 20


def format_npu(npu_raw: str) -> str:
    """
    Formata número de processo unificado (20 dígitos) para padrão CNJ.
    Ex: 08018940620248190010 → 0801894-06.2024.8.19.0010
    Formato: NNNNNNN-DD.AAAA.J.TR.OOOO
    """
    if not npu_raw or len(npu_raw) != 20 or not npu_raw.isdigit():
        return npu_raw
    return (
        f"{npu_raw[0:7]}-{npu_raw[7:9]}.{npu_raw[9:13]}"
        f".{npu_raw[13]}.{npu_raw[14:16]}.{npu_raw[16:20]}"
    )


class DJENCrawler:
    """Crawler para o DJEN via API pública Comunica PJe (inteiro teor)."""

    def __init__(self):
        self.matcher = KeywordMatcher()

    async def _fetch_page(
        self,
        client: httpx.AsyncClient,
        params: dict,
    ) -> dict | None:
        """Executa GET na API Comunica com retry."""
        url = COMUNICA_API
        last_error = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()

                if data.get("status") != "success":
                    logger.warning(
                        "Comunica API: status=%s msg=%s",
                        data.get("status"), data.get("message"),
                    )
                    return None

                return data

            except httpx.HTTPStatusError as e:
                last_error = e
                status = e.response.status_code
                logger.warning(
                    "Comunica API: HTTP %d (tentativa %d/%d)",
                    status, attempt, MAX_RETRIES,
                )
                if status == 429:
                    wait = RETRY_BACKOFF * (2 ** attempt)
                    await asyncio.sleep(wait)
                elif status >= 500:
                    wait = RETRY_BACKOFF * attempt
                    await asyncio.sleep(wait)
                else:
                    raise RuntimeError(
                        f"API Comunica: HTTP {status} — {e.response.text[:300]}"
                    )

            except httpx.RequestError as e:
                last_error = e
                logger.warning(
                    "Comunica API: erro de conexão (tentativa %d/%d): %s",
                    attempt, MAX_RETRIES, str(e),
                )

            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF * (2 ** (attempt - 1))
                await asyncio.sleep(wait)

        raise RuntimeError(
            f"Comunica API: falha após {MAX_RETRIES} tentativas. "
            f"Último erro: {last_error}"
        )

    async def _fetch_all_for_term(
        self,
        client: httpx.AsyncClient,
        data_iso: str,
        search_term: str,
        seen_ids: set[int],
    ) -> list[dict]:
        """
        Busca TODAS as páginas para um termo de busca específico.
        Retorna items crus da API, deduplicados pelo `id`.
        """
        all_items = []
        page = 1

        while page <= MAX_PAGES_PER_TERM:
            params = {
                "siglaTribunal": "TJRJ",
                "texto": search_term,
                "dataDisponibilizacaoInicio": data_iso,
                "dataDisponibilizacaoFim": data_iso,
                "pagina": page,
            }

            data = await self._fetch_page(client, params)
            if not data:
                break

            items = data.get("items", [])
            total_count = data.get("count", 0)

            if not items:
                break

            novos = 0
            for item in items:
                item_id = item.get("id")
                if item_id and item_id not in seen_ids:
                    seen_ids.add(item_id)
                    all_items.append(item)
                    novos += 1

            logger.info(
                "DJEN [%s] pag %d: %d items (%d novos) — total API: %d",
                search_term, page, len(items), novos, total_count,
            )

            # Se retornou menos que página cheia, é a última
            if len(items) < ITEMS_PER_PAGE:
                break

            page += 1
            # Pausa entre páginas para não sobrecarregar
            await asyncio.sleep(0.3)

        return all_items

    def _extract_publication(self, item: dict, idx: int) -> dict:
        """
        Extrai dados estruturados de um item da API Comunica.
        O campo `texto` contém o INTEIRO TEOR do despacho judicial.
        """
        numero_processo_raw = item.get("numero_processo", "")
        numero_processo_fmt = item.get("numeroprocessocommascara", "")
        if not numero_processo_fmt:
            numero_processo_fmt = format_npu(numero_processo_raw)

        # Destinatários (partes)
        destinatarios = item.get("destinatarios", [])
        partes = []
        for d in destinatarios:
            if isinstance(d, dict):
                nome = d.get("nome", "")
                polo = d.get("polo", "")
                polo_label = {"A": "AUTOR", "P": "RÉU", "D": "DEFENSOR"}.get(polo, polo)
                if nome:
                    partes.append(f"{polo_label}: {nome}")

        # Advogados
        advogados_raw = item.get("destinatarioadvogados", [])
        advogados = []
        for a in advogados_raw:
            if isinstance(a, dict):
                adv = a.get("advogado", {})
                if isinstance(adv, dict) and adv.get("nome"):
                    oab = f"OAB/{adv.get('uf_oab', '??')}-{adv.get('numero_oab', '?')}"
                    advogados.append(f"{adv['nome']} ({oab})")

        texto_inteiro_teor = item.get("texto", "")

        return {
            "pagina": idx + 1,
            "texto": texto_inteiro_teor,
            "numero_processo": numero_processo_fmt,
            "numero_processo_raw": numero_processo_raw,
            "classe": item.get("nomeClasse", ""),
            "classe_codigo": item.get("codigoClasse", ""),
            "orgao_julgador": item.get("nomeOrgao", ""),
            "tipo_comunicacao": item.get("tipoComunicacao", ""),
            "tipo_documento": item.get("tipoDocumento", ""),
            "data_disponibilizacao": item.get("data_disponibilizacao", ""),
            "link": item.get("link") or "",
            "comunicacao_id": item.get("id"),
            "partes": partes,
            "advogados": advogados,
            "fonte": "DJEN/Comunica",
        }

    def _analyze_publications(self, publications: list[dict]) -> dict:
        """
        Analisa publicações com KeywordMatcher no INTEIRO TEOR.

        O KeywordMatcher roda sobre o texto completo do despacho,
        não sobre resumos de movimentos.
        """
        resultado_paginas = []
        total_matches = 0
        paginas_com_match = 0

        for pub in publications:
            texto = pub["texto"]
            if not texto or len(texto.strip()) < 20:
                continue

            matches = self.matcher.match_all(texto)

            if not matches:
                continue

            has_relevant = any(m.category in RELEVANT_CATEGORIES for m in matches)
            if not has_relevant:
                continue

            priority = self.matcher.classify_priority(texto)
            has_exclusion = self.matcher.has_exclusion_signals(texto)
            has_positive_ctx = self.matcher.has_positive_context(texto)

            # Se tem exclusão e NÃO tem trigger forte, pula
            if has_exclusion:
                has_trigger = any(m.category == "TRIGGER" for m in matches)
                if not has_trigger:
                    continue

            paginas_com_match += 1
            total_matches += len(matches)

            match_dicts = [
                {
                    "matched_term": m.matched_term,
                    "context_snippet": m.context_snippet,
                    "category": m.category,
                    "priority": m.priority,
                }
                for m in matches
            ]

            resultado_paginas.append({
                "pagina": pub["pagina"],
                "texto": texto,
                "priority": priority,
                "has_exclusion": has_exclusion,
                "has_positive_context": has_positive_ctx,
                "numero_processo": pub.get("numero_processo", ""),
                "numero_processo_raw": pub.get("numero_processo_raw", ""),
                "classe": pub.get("classe", ""),
                "classe_codigo": pub.get("classe_codigo", ""),
                "orgao_julgador": pub.get("orgao_julgador", ""),
                "tipo_comunicacao": pub.get("tipo_comunicacao", ""),
                "tipo_documento": pub.get("tipo_documento", ""),
                "data_disponibilizacao": pub.get("data_disponibilizacao", ""),
                "link": pub.get("link", ""),
                "comunicacao_id": pub.get("comunicacao_id"),
                "partes": pub.get("partes", []),
                "advogados": pub.get("advogados", []),
                "fonte": pub.get("fonte", "DJEN/Comunica"),
                "matches": match_dicts,
            })

        # Ordenar por prioridade
        priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "NONE": 3}
        resultado_paginas.sort(
            key=lambda p: priority_order.get(p["priority"], 3)
        )

        return {
            "total_paginas": len(publications),
            "paginas_com_match": paginas_com_match,
            "total_matches": total_matches,
            "paginas": resultado_paginas,
        }

    async def fetch_tjrj_publications(self, data: str) -> dict:
        """
        Busca publicações do TJRJ no DJEN para uma data específica.

        Executa múltiplas queries (uma por termo de busca),
        deduplica por id da comunicação, e analisa com KeywordMatcher
        no INTEIRO TEOR de cada despacho.
        """
        try:
            dt = datetime.strptime(data, "%d/%m/%Y")
        except ValueError:
            raise ValueError(f"Data inválida: {data}. Use DD/MM/YYYY.")

        data_iso = dt.strftime("%Y-%m-%d")

        logger.info("DJEN Crawler v2: buscando TJRJ %s (API Comunica)", data)

        seen_ids: set[int] = set()
        all_raw_items: list[dict] = []

        async with httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=30.0),
            headers=HTTP_HEADERS,
        ) as client:
            for term in SEARCH_TERMS:
                try:
                    items = await self._fetch_all_for_term(
                        client, data_iso, term, seen_ids,
                    )
                    all_raw_items.extend(items)
                    logger.info(
                        "DJEN [%s]: +%d items (total acumulado: %d)",
                        term, len(items), len(all_raw_items),
                    )
                except Exception as e:
                    logger.error("DJEN [%s]: erro: %s", term, e)
                    # Continua com os outros termos
                    continue

                # Pausa entre termos
                await asyncio.sleep(0.5)

        logger.info(
            "DJEN Crawler v2: %d publicações únicas para %s",
            len(all_raw_items), data,
        )

        # Extrair e estruturar
        publications = [
            self._extract_publication(item, idx)
            for idx, item in enumerate(all_raw_items)
        ]

        # Analisar com KeywordMatcher no inteiro teor
        analise = self._analyze_publications(publications)

        logger.info(
            "DJEN Crawler v2: %d relevantes (%d matches) em %s",
            analise["paginas_com_match"], analise["total_matches"], data,
        )

        return analise

    async def buscar_e_processar(
        self,
        data: str,
        user_id: int,
        db: AsyncSession,
        forcar: bool = False,
    ) -> dict:
        """Pipeline completo: busca DJEN → analisa inteiro teor → salva no DB."""
        caderno = "DJEN"

        # Verificar cache
        if not forcar:
            existe = await db.execute(
                select(DiarioDownload).where(
                    DiarioDownload.data_diario == data,
                    DiarioDownload.caderno == caderno,
                    DiarioDownload.user_id == user_id,
                    DiarioDownload.status == "sucesso",
                )
            )
            registro = existe.scalars().first()
            if registro and registro.keyword_report:
                try:
                    report = json.loads(registro.keyword_report)
                    return {
                        "arquivo": f"djen_{data}_{caderno}",
                        "status": "ja_processado",
                        "total_paginas": report.get("total_paginas", 0),
                        "paginas_com_match": report.get("paginas_com_match", 0),
                        "total_matches": report.get("total_matches", 0),
                        "paginas": report.get("paginas", []),
                        "mensagem": (
                            f"DJEN de {data} já processado "
                            f"({report.get('total_matches', 0)} detecções em "
                            f"{report.get('paginas_com_match', 0)} publicações). "
                            f"Marque 'Reprocessar' para forçar."
                        ),
                    }
                except (json.JSONDecodeError, AttributeError):
                    forcar = True

        # Buscar ou reusar registro de download
        download = None
        if forcar:
            existe = await db.execute(
                select(DiarioDownload).where(
                    DiarioDownload.data_diario == data,
                    DiarioDownload.caderno == caderno,
                    DiarioDownload.user_id == user_id,
                )
            )
            download = existe.scalars().first()

        if not download:
            download = DiarioDownload(
                data_diario=data,
                caderno=caderno,
                status="processando",
                user_id=user_id,
            )
            db.add(download)

        download.status = "processando"
        await db.flush()

        try:
            resultado = await self.fetch_tjrj_publications(data)

            keyword_report = {
                "total_paginas": resultado["total_paginas"],
                "paginas_com_match": resultado["paginas_com_match"],
                "total_matches": resultado["total_matches"],
                "paginas": resultado["paginas"],
            }
            download.keyword_report = json.dumps(keyword_report, ensure_ascii=False)
            download.status = "sucesso"
            download.total_publicacoes = resultado["total_matches"]
            download.novas = resultado["paginas_com_match"]
            download.duplicadas = 0
            await db.commit()

            resultado["arquivo"] = f"djen_{data}_{caderno}"
            resultado["status"] = "concluido"
            resultado["mensagem"] = (
                f"DJEN ({data}) — {resultado['paginas_com_match']} "
                f"publicações com despacho de precatório/RPV "
                f"({resultado['total_matches']} detecções). "
                f"Fonte: API Comunica PJe (inteiro teor)."
            )
            return resultado

        except (ValueError, RuntimeError) as e:
            download.status = "erro"
            download.erro_detalhe = str(e)
            await db.commit()
            raise

        except Exception as e:
            download.status = "erro"
            download.erro_detalhe = str(e)
            await db.commit()
            logger.error("DJEN Crawler v2: erro inesperado: %s", e)
            raise RuntimeError(f"Erro ao buscar DJEN: {str(e)}")
