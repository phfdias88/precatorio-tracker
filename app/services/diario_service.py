"""
DiarioService – Orquestra o processamento de Diários de Justiça.

Pipeline SHIFT LEFT:
  1. Recebe PDF (upload ou caminho local) ou texto bruto
  2. DJRJParser extrai texto por página
  3. KeywordMatcher analisa cada página com frases de GATILHO
  4. Filtro de exclusão descarta precatórios já formados
  5. Retorna relatório priorizado (HIGH > MEDIUM > LOW)

O relatório do dia é lido do campo keyword_report do DiarioDownload.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.diario_download import DiarioDownload
from app.services.parsers.djrj_parser import DJRJParser
from app.services.keywords.matcher import KeywordMatcher, RELEVANT_CATEGORIES

logger = logging.getLogger(__name__)


class DiarioService:
    """
    Serviço de processamento de Diários de Justiça.
    SHIFT LEFT: Foco em despachos de expedição, não precatórios formados.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.parser = DJRJParser()
        self.matcher = KeywordMatcher()

    def _analisar_paginas(self, paginas: list[dict]) -> dict:
        """
        Roda KeywordMatcher em cada página com lógica Shift Left:
        1. Busca frases de gatilho (TRIGGER, RPV, RENUNCIA, CESSAO, ART100)
        2. Aplica filtro de exclusão (descarta precatórios já formados)
        3. Classifica prioridade (HIGH/MEDIUM/LOW)
        4. Ordena por prioridade (HIGH primeiro)

        Args:
            paginas: [{pagina: int, texto: str}, ...]

        Returns:
            {
                total_paginas: int,
                paginas_com_match: int,
                total_matches: int,
                paginas: [{pagina, texto, priority, has_exclusion, has_positive_context,
                           matches: [{matched_term, context_snippet, category, priority}]}]
            }
        """
        resultado_paginas = []
        total_matches = 0
        paginas_com_match = 0

        for pg in paginas:
            texto = pg["texto"]
            matches = self.matcher.match_all(texto)
            if not matches:
                continue

            # Só incluir página se tiver pelo menos um match de categoria relevante
            has_relevant = any(m.category in RELEVANT_CATEGORIES for m in matches)
            if not has_relevant:
                continue

            # Calcular prioridade e sinais de exclusão
            priority = self.matcher.classify_priority(texto)
            has_exclusion = self.matcher.has_exclusion_signals(texto)
            has_positive_ctx = self.matcher.has_positive_context(texto)

            # Se tem exclusão e NÃO tem trigger HIGH → descartar
            if has_exclusion:
                has_trigger = any(m.category == "TRIGGER" for m in matches)
                if not has_trigger:
                    logger.debug(
                        "Página %d descartada: exclusão sem trigger (precatório formado)",
                        pg["pagina"],
                    )
                    continue

            paginas_com_match += 1
            total_matches += len(matches)
            resultado_paginas.append({
                "pagina": pg["pagina"],
                "texto": texto,
                "priority": priority,
                "has_exclusion": has_exclusion,
                "has_positive_context": has_positive_ctx,
                "matches": [
                    {
                        "matched_term": m.matched_term,
                        "context_snippet": m.context_snippet,
                        "category": m.category,
                        "priority": m.priority,
                    }
                    for m in matches
                ],
            })

        # Ordenar: HIGH primeiro, depois MEDIUM, depois LOW
        priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "NONE": 3}
        resultado_paginas.sort(
            key=lambda p: priority_order.get(p["priority"], 3)
        )

        return {
            "total_paginas": len(paginas),
            "paginas_com_match": paginas_com_match,
            "total_matches": total_matches,
            "paginas": resultado_paginas,
        }

    async def processar_pdf(
        self,
        caminho_pdf: str | Path,
        user_id: int,
        data_fallback: str | None = None,
    ) -> dict:
        """
        Processa um PDF de diário de justiça — extrai texto por página
        e roda KeywordMatcher com lógica Shift Left.
        """
        caminho = Path(caminho_pdf)
        logger.info("DiarioService: Iniciando processamento de %s", caminho.name)

        paginas = self.parser.extrair_texto_paginas(caminho)

        if not paginas:
            return {
                "arquivo": caminho.name,
                "status": "concluido",
                "total_paginas": 0,
                "paginas_com_match": 0,
                "total_matches": 0,
                "paginas": [],
            }

        analise = self._analisar_paginas(paginas)

        resultado = {
            "arquivo": caminho.name,
            "status": "concluido",
            **analise,
        }

        logger.info(
            "DiarioService: %s → %d páginas, %d com despachos relevantes, %d matches total",
            caminho.name, analise["total_paginas"],
            analise["paginas_com_match"], analise["total_matches"],
        )
        return resultado

    async def processar_texto(
        self,
        texto: str,
        nome_arquivo: str,
        user_id: int,
    ) -> dict:
        """Processa texto bruto de diário com lógica Shift Left."""
        paginas = self.parser.extrair_texto_string(texto)

        if not paginas:
            return {
                "arquivo": nome_arquivo,
                "status": "concluido",
                "total_paginas": 0,
                "paginas_com_match": 0,
                "total_matches": 0,
                "paginas": [],
            }

        analise = self._analisar_paginas(paginas)

        return {
            "arquivo": nome_arquivo,
            "status": "concluido",
            **analise,
        }

    async def relatorio_diario(
        self,
        data: str,
        user_id: int,
    ) -> dict:
        """
        Gera relatório diário Shift Left lendo keyword_report dos DiarioDownload.
        Filtra por categorias relevantes e ordena por prioridade.
        """
        try:
            dt = datetime.strptime(data, "%Y-%m-%d")
            data_br = dt.strftime("%d/%m/%Y")
        except ValueError:
            data_br = data

        query = (
            select(DiarioDownload)
            .where(
                DiarioDownload.user_id == user_id,
                DiarioDownload.data_diario == data_br,
                DiarioDownload.status == "sucesso",
            )
            .order_by(DiarioDownload.caderno.asc())
        )
        result = await self.db.execute(query)
        downloads = result.scalars().all()

        todas_paginas = []
        total_matches = 0

        for dl in downloads:
            if dl.keyword_report:
                try:
                    report = json.loads(dl.keyword_report)
                    for pg in report.get("paginas", []):
                        matches = pg.get("matches", [])
                        # Filtrar: só incluir página se tiver match de categoria relevante
                        has_relevant = any(
                            m.get("category") in RELEVANT_CATEGORIES
                            for m in matches
                        )
                        if not has_relevant:
                            continue

                        pg["caderno"] = dl.caderno
                        pg["arquivo_origem"] = (
                            f"djrj_{dl.data_diario.replace('/', '-')}_{dl.caderno}.pdf"
                        )
                        todas_paginas.append(pg)
                        total_matches += len(matches)
                except (json.JSONDecodeError, AttributeError):
                    logger.warning(
                        "DiarioService: keyword_report inválido no download %d",
                        dl.id,
                    )

        # Ordenar por prioridade: HIGH primeiro
        priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "NONE": 3}
        todas_paginas.sort(
            key=lambda p: priority_order.get(p.get("priority", "NONE"), 3)
        )

        return {
            "titulo": f"Despachos de Expedição — {data_br}",
            "data": data,
            "data_br": data_br,
            "total": total_matches,
            "total_paginas": len(todas_paginas),
            "paginas": todas_paginas,
        }
