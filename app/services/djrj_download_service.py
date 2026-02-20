"""
DJRJDownloadService – Download automático de PDFs do Diário de Justiça do RJ.

O TJRJ usa um processo de dois passos:
  1. GET pdf.aspx?dtPub=DD/MM/YYYY&caderno=X&pagina=-1 → HTML com GUID
  2. GET Handlers/DownloadPdf.ashx?guid=<GUID> → PDF binário

Cadernos:
  A = Administrativo
  S = Judicial 2ª Instância (descontinuado no DJERJ após 12/11/2024 → DJEN)
  C = Judicial 1ª Instância Capital (descontinuado no DJERJ após 12/11/2024 → DJEN)
  I = Judicial 1ª Instância Interior (descontinuado no DJERJ após 12/11/2024 → DJEN)
  E = Editais e Leilões

Nota: A partir de 13/11/2024, os cadernos judiciais (S, C, I) migraram para o
Diário de Justiça Eletrônico Nacional (DJEN) em https://comunica.pje.jus.br/consulta.
Apenas os cadernos A (Administrativo) e E (Editais) permanecem no DJERJ/TJRJ.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.diario_download import DiarioDownload
from app.services.diario_service import DiarioService

logger = logging.getLogger(__name__)

BASE_URL = "https://www3.tjrj.jus.br/consultadje"

CADERNOS = {
    "A": "I - Administrativo",
    "S": "II - Judicial 2ª Instância",
    "C": "III - Judicial 1ª Instância (Capital)",
    "I": "IV - Judicial 1ª Instância (Interior)",
    "E": "V - Editais e Leilões",
}

# Data de migração dos cadernos judiciais para DJEN
DJEN_MIGRATION_DATE = "13/11/2024"
CADERNOS_DESCONTINUADOS = {"S", "C", "I"}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8",
    "Referer": f"{BASE_URL}/ConsultaDJE.aspx",
}

PDF_HEADERS = {
    "User-Agent": HEADERS["User-Agent"],
    "Accept": "application/pdf,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9",
    "Referer": f"{BASE_URL}/pdf.aspx",
}

MAX_RETRIES = 3
RETRY_BACKOFF = 2  # seconds, doubles each retry

# Regex para extrair GUID do hdnPrintUrl ou iframe src
GUID_PATTERN = re.compile(r"guid=([a-f0-9\-]+\.pdf)", re.IGNORECASE)
NO_DATA_PATTERN = re.compile(r"There is no row at position", re.IGNORECASE)


class DJRJDownloadService:
    """Serviço para download automático de PDFs do DJRJ."""

    async def baixar_diario(self, data: str, caderno: str) -> Path:
        """
        Baixa o PDF do DJRJ para a data e caderno especificados.

        Processo de dois passos:
        1. GET pdf.aspx → HTML com GUID do PDF
        2. GET DownloadPdf.ashx?guid=<GUID> → PDF binário

        Args:
            data: Data no formato DD/MM/YYYY
            caderno: Letra do caderno (A, S, C, I, E)

        Returns:
            Path do arquivo PDF temporário

        Raises:
            ValueError: Se caderno inválido, data sem diário, ou caderno descontinuado
            RuntimeError: Se download falhar após retries
        """
        caderno = caderno.upper()
        if caderno not in CADERNOS:
            raise ValueError(
                f"Caderno '{caderno}' inválido. Válidos: {', '.join(CADERNOS.keys())}"
            )

        viewer_url = f"{BASE_URL}/pdf.aspx?dtPub={data}&caderno={caderno}&pagina=-1"
        logger.info("DJRJ Download: %s (caderno %s)", data, caderno)

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(120.0, connect=30.0),
                    follow_redirects=True,
                ) as client:
                    # Passo 1: Obter página do viewer para extrair GUID
                    resp = await client.get(viewer_url, headers=HEADERS)
                    resp.raise_for_status()

                    html = resp.text

                    # Verificar se o diário existe para esta data
                    if NO_DATA_PATTERN.search(html):
                        raise ValueError(
                            f"Diário não disponível para {data} caderno {caderno}. "
                            f"Verifique se a data é um dia útil com publicações."
                        )

                    # Extrair GUID do HTML
                    guid_match = GUID_PATTERN.search(html)
                    if not guid_match:
                        raise ValueError(
                            f"Não foi possível extrair o GUID do PDF para "
                            f"{data} caderno {caderno}. "
                            f"O formato da página do TJRJ pode ter mudado."
                        )

                    guid = guid_match.group(1)
                    logger.info("DJRJ: GUID extraído: %s", guid)

                    # Passo 2: Baixar o PDF real usando o GUID (mesma sessão/cookies)
                    pdf_url = (
                        f"{BASE_URL}/Handlers/DownloadPdf.ashx?guid={guid}"
                    )
                    pdf_resp = await client.get(pdf_url, headers=PDF_HEADERS)
                    pdf_resp.raise_for_status()

                    content = pdf_resp.content

                    # Validar que é PDF (magic bytes)
                    if not content[:5].startswith(b"%PDF"):
                        raise ValueError(
                            "Resposta do TJRJ não é um PDF válido. "
                            "O GUID pode ter expirado."
                        )

                    # Salvar em temp
                    with NamedTemporaryFile(
                        suffix=".pdf",
                        delete=False,
                        prefix=f"djrj_{data.replace('/', '-')}_{caderno}_",
                    ) as tmp:
                        tmp.write(content)
                        tmp_path = Path(tmp.name)

                    size_mb = len(content) / (1024 * 1024)
                    logger.info(
                        "DJRJ Download OK: %.1f MB → %s", size_mb, tmp_path.name
                    )
                    return tmp_path

            except httpx.HTTPStatusError as e:
                last_error = e
                status = e.response.status_code
                if status == 404:
                    raise ValueError(
                        f"Diário não encontrado para {data} caderno {caderno}. "
                        f"Verifique se a data é um dia útil."
                    )
                logger.warning(
                    "DJRJ Download: HTTP %d (tentativa %d/%d)",
                    status, attempt, MAX_RETRIES,
                )

            except httpx.RequestError as e:
                last_error = e
                logger.warning(
                    "DJRJ Download: erro de conexão (tentativa %d/%d): %s",
                    attempt, MAX_RETRIES, str(e),
                )

            except ValueError:
                raise  # não fazer retry em erros de validação

            if attempt < MAX_RETRIES:
                wait = RETRY_BACKOFF * (2 ** (attempt - 1))
                logger.info("DJRJ Download: aguardando %ds antes de retry...", wait)
                await asyncio.sleep(wait)

        raise RuntimeError(
            f"Falha ao baixar DJRJ após {MAX_RETRIES} tentativas. "
            f"Último erro: {last_error}"
        )

    async def buscar_e_processar(
        self,
        data: str,
        caderno: str,
        user_id: int,
        db: AsyncSession,
        forcar: bool = False,
    ) -> dict:
        """
        Baixa o PDF do DJRJ e processa as publicações.

        Args:
            data: Data no formato DD/MM/YYYY
            caderno: Letra do caderno (A, S, C, I, E)
            user_id: ID do usuário
            db: Sessão do banco de dados
            forcar: Se True, reprocessa mesmo que já tenha sido baixado

        Returns:
            Dict com resultado do processamento
        """
        caderno = caderno.upper()

        # Verificar se já foi processado
        if not forcar:
            existe = await db.execute(
                select(DiarioDownload).where(
                    DiarioDownload.data_diario == data,
                    DiarioDownload.caderno == caderno,
                    DiarioDownload.user_id == user_id,
                    DiarioDownload.status == "sucesso",
                )
            )
            registro_existente = existe.scalars().first()
            if registro_existente and registro_existente.keyword_report:
                # Retornar keyword_report salvo
                try:
                    report = json.loads(registro_existente.keyword_report)
                    paginas_salvas = report.get("paginas", [])
                    total_paginas = report.get("total_paginas", len(paginas_salvas))
                    paginas_com_match = report.get("paginas_com_match", len(paginas_salvas))
                    total_matches = report.get("total_matches", 0)
                except (json.JSONDecodeError, AttributeError):
                    paginas_salvas = []
                    total_paginas = 0
                    paginas_com_match = 0
                    total_matches = 0

                return {
                    "arquivo": f"djrj_{data}_{caderno}.pdf",
                    "status": "ja_processado",
                    "total_paginas": total_paginas,
                    "paginas_com_match": paginas_com_match,
                    "total_matches": total_matches,
                    "paginas": paginas_salvas,
                    "mensagem": (
                        f"Diário de {data} caderno {caderno} já foi processado "
                        f"({total_matches} matches em {paginas_com_match} pág.). "
                        f"Marque 'Reprocessar' para forçar."
                    ),
                }
            # Se registro existe mas sem keyword_report, reprocessar automaticamente
            if registro_existente and not registro_existente.keyword_report:
                logger.info(
                    "DJRJ: Registro antigo sem keyword_report para %s/%s — reprocessando",
                    data, caderno,
                )
                forcar = True  # Forçar reprocessamento, reutilizando registro

        # Reutilizar registro existente se forçando reprocessamento, senão criar novo
        if forcar:
            existe = await db.execute(
                select(DiarioDownload).where(
                    DiarioDownload.data_diario == data,
                    DiarioDownload.caderno == caderno,
                    DiarioDownload.user_id == user_id,
                    DiarioDownload.status == "sucesso",
                )
            )
            download = existe.scalars().first()

        if not forcar or not download:
            download = DiarioDownload(
                data_diario=data,
                caderno=caderno,
                status="processando",
                user_id=user_id,
            )
            db.add(download)

        download.status = "processando"
        await db.flush()

        tmp_path = None
        try:
            # 1. Baixar PDF
            tmp_path = await self.baixar_diario(data, caderno)

            # 2. Processar via DiarioService (KeywordMatcher)
            service = DiarioService(db)
            resultado = await service.processar_pdf(tmp_path, user_id)

            logger.info(
                "DJRJ Pipeline resultado: total_paginas=%s, paginas_com_match=%s, "
                "total_matches=%s, len(paginas)=%s",
                resultado.get("total_paginas"),
                resultado.get("paginas_com_match"),
                resultado.get("total_matches"),
                len(resultado.get("paginas", [])),
            )

            # 3. Salvar keyword_report como JSON no DiarioDownload
            keyword_report = {
                "total_paginas": resultado["total_paginas"],
                "paginas_com_match": resultado["paginas_com_match"],
                "total_matches": resultado["total_matches"],
                "paginas": resultado["paginas"],
            }
            report_json = json.dumps(keyword_report, ensure_ascii=False)
            download.keyword_report = report_json

            logger.info(
                "DJRJ: keyword_report salvo (%d chars) para %s/%s",
                len(report_json), data, caderno,
            )

            # 4. Atualizar registro de download
            download.status = "sucesso"
            download.total_publicacoes = resultado["total_matches"]
            download.novas = resultado["paginas_com_match"]
            download.duplicadas = 0
            await db.commit()

            logger.info(
                "DJRJ: Commit OK — total_publicacoes=%d, novas=%d, keyword_report IS NULL=%s",
                download.total_publicacoes, download.novas,
                download.keyword_report is None,
            )

            resultado["mensagem"] = (
                f"PDF do DJRJ ({data} caderno {caderno}) baixado e processado com sucesso."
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
            logger.error("DJRJ: Erro inesperado: %s", e)
            raise RuntimeError(f"Erro ao processar diário: {str(e)}")

        finally:
            # Limpar arquivo temporário
            if tmp_path and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass
