"""
Crawler Service – Motor de busca de processos judiciais via API DataJud/CNJ.

Utiliza a API pública do DataJud (Conselho Nacional de Justiça) para buscar
processos reais em todos os tribunais do Brasil. A API é baseada em
Elasticsearch e permite consultas por número de processo, CPF/CNPJ, etc.

Arquitetura: Strategy pattern — cada tribunal é um endpoint diferente
da mesma API, encapsulado numa estratégia única (DataJudStrategy).
"""

import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────
# API DataJud - Configuração
# ──────────────────────────────────────────────────────────────────────

DATAJUD_BASE_URL = "https://api-publica.datajud.cnj.jus.br"
DATAJUD_API_KEY = "cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw=="

# Mapeamento tribunal → alias do endpoint DataJud
# Formato do endpoint: POST {base}/api_publica_{alias}/_search
TRIBUNAIS_DATAJUD: dict[str, str] = {
    # Tribunais Regionais Federais
    "TRF1": "trf1",
    "TRF2": "trf2",
    "TRF3": "trf3",
    "TRF4": "trf4",
    "TRF5": "trf5",
    "TRF6": "trf6",
    # Tribunais Superiores
    "STF": "stf",
    "STJ": "stj",
    "TST": "tst",
    "TSE": "tse",
    "STM": "stm",
    # Tribunais de Justiça Estaduais
    "TJAC": "tjac",
    "TJAL": "tjal",
    "TJAM": "tjam",
    "TJAP": "tjap",
    "TJBA": "tjba",
    "TJCE": "tjce",
    "TJDFT": "tjdft",
    "TJES": "tjes",
    "TJGO": "tjgo",
    "TJMA": "tjma",
    "TJMG": "tjmg",
    "TJMS": "tjms",
    "TJMT": "tjmt",
    "TJPA": "tjpa",
    "TJPB": "tjpb",
    "TJPE": "tjpe",
    "TJPI": "tjpi",
    "TJPR": "tjpr",
    "TJRJ": "tjrj",
    "TJRN": "tjrn",
    "TJRO": "tjro",
    "TJRR": "tjrr",
    "TJRS": "tjrs",
    "TJSC": "tjsc",
    "TJSE": "tjse",
    "TJSP": "tjsp",
    "TJTO": "tjto",
    # Tribunais Regionais do Trabalho
    "TRT1": "trt1",
    "TRT2": "trt2",
    "TRT3": "trt3",
    "TRT4": "trt4",
    "TRT5": "trt5",
    "TRT6": "trt6",
    "TRT7": "trt7",
    "TRT8": "trt8",
    "TRT9": "trt9",
    "TRT10": "trt10",
    "TRT11": "trt11",
    "TRT12": "trt12",
    "TRT13": "trt13",
    "TRT14": "trt14",
    "TRT15": "trt15",
    "TRT16": "trt16",
    "TRT17": "trt17",
    "TRT18": "trt18",
    "TRT19": "trt19",
    "TRT20": "trt20",
    "TRT21": "trt21",
    "TRT22": "trt22",
    "TRT23": "trt23",
    "TRT24": "trt24",
}


@dataclass
class PrecatorioExtraido:
    """Estrutura padronizada de um processo extraído de qualquer fonte."""
    numero_processo: str
    cpf_cnpj: str
    beneficiario: str
    valor: Decimal
    tribunal: str
    vara: str | None
    data_publicacao: datetime | None
    # Campos extras do DataJud
    classe: str | None = None
    assuntos: list[str] = field(default_factory=list)
    grau: str | None = None


class TribunalStrategy(ABC):
    """Interface para estratégias de extração por tribunal."""

    @abstractmethod
    async def buscar(self, termo: str) -> list[PrecatorioExtraido]:
        ...


class DataJudStrategy(TribunalStrategy):
    """
    Estratégia real que consulta a API pública do DataJud/CNJ.

    Endpoint: POST {base_url}/api_publica_{alias}/_search
    Auth: APIKey no header Authorization
    Body: Query Elasticsearch

    A busca suporta:
      - Número de processo (ex: "00008323520184013202")
      - Busca genérica por termo
    """

    def __init__(self, tribunal: str, alias: str):
        self.tribunal = tribunal
        self.alias = alias
        self.endpoint = f"{DATAJUD_BASE_URL}/api_publica_{alias}/_search"

    def _limpar_termo(self, termo: str) -> str:
        """Remove pontuação do termo para facilitar a busca."""
        return re.sub(r"[.\-/]", "", termo.strip())

    def _build_query(self, termo: str) -> dict[str, Any]:
        """
        Constrói a query Elasticsearch para o DataJud.

        Se o termo parecer um número de processo (apenas dígitos com 15+ chars),
        faz match exato. Caso contrário, faz multi_match em campos relevantes.
        """
        termo_limpo = self._limpar_termo(termo)

        # Se o termo é composto só por dígitos e tem tamanho de processo (20 dígitos CNJ)
        if termo_limpo.isdigit() and len(termo_limpo) >= 11:
            return {
                "size": 10,
                "query": {
                    "bool": {
                        "should": [
                            {"match": {"numeroProcesso": termo_limpo}},
                            {"match": {"numeroProcesso": termo}},
                        ],
                        "minimum_should_match": 1,
                    }
                },
                "sort": [{"dataAjuizamento": {"order": "desc"}}],
            }

        # Busca genérica
        return {
            "size": 10,
            "query": {
                "bool": {
                    "should": [
                        {"match": {"numeroProcesso": termo}},
                        {"match_phrase": {"orgaoJulgador.nome": termo}},
                        {"match_phrase": {"classe.nome": termo}},
                    ],
                    "minimum_should_match": 1,
                }
            },
            "sort": [{"dataAjuizamento": {"order": "desc"}}],
        }

    def _parse_resultado(self, hit: dict[str, Any]) -> PrecatorioExtraido:
        """
        Converte um hit do Elasticsearch/DataJud em PrecatorioExtraido.

        Campos do DataJud (_source):
          - numeroProcesso: str (ex: "00008323520184013202")
          - classe: {codigo: int, nome: str}
          - tribunal: str (ex: "TRF1")
          - dataAjuizamento: str ISO (ex: "2018-01-01T00:00:00.000Z")
          - orgaoJulgador: {codigo: int, nome: str}
          - assuntos: [{codigo: int, nome: str}, ...]
          - movimentos: [{codigo: int, nome: str, dataHora: str}, ...]
          - grau: str (ex: "JE", "G1", "G2", "SUP", "REsp")
          - nivelSigilo: int
        """
        source = hit.get("_source", {})

        numero = source.get("numeroProcesso", "")

        # Tribunal
        tribunal_nome = source.get("tribunal", self.tribunal)

        # Classe processual
        classe_info = source.get("classe", {})
        classe_nome = classe_info.get("nome", "") if isinstance(classe_info, dict) else str(classe_info)

        # Órgão julgador (vara)
        orgao = source.get("orgaoJulgador", {})
        vara = orgao.get("nome", None) if isinstance(orgao, dict) else None

        # Data de ajuizamento
        data_str = source.get("dataAjuizamento")
        data_pub = None
        if data_str:
            try:
                data_pub = datetime.fromisoformat(data_str.replace("Z", "+00:00"))
            except (ValueError, AttributeError):
                pass

        # Assuntos
        assuntos_raw = source.get("assuntos", [])
        assuntos = []
        if isinstance(assuntos_raw, list):
            for a in assuntos_raw:
                if isinstance(a, dict) and "nome" in a:
                    assuntos.append(a["nome"])

        # Grau
        grau = source.get("grau", None)

        # Movimentos - pegar valor se houver (alguns movimentos incluem valores)
        valor = Decimal("0.00")
        movimentos = source.get("movimentos", [])
        if isinstance(movimentos, list):
            for mov in movimentos:
                if isinstance(mov, dict):
                    # Checar complementos por valor monetário
                    complementos = mov.get("complementosTabelados", [])
                    if isinstance(complementos, list):
                        for comp in complementos:
                            if isinstance(comp, dict):
                                val = comp.get("valor")
                                if val and isinstance(val, (int, float)):
                                    try:
                                        v = Decimal(str(val))
                                        if v > valor:
                                            valor = v
                                    except Exception:
                                        pass

        # Se não encontrou valor nos movimentos, usar um valor simbólico
        if valor == Decimal("0.00"):
            valor = Decimal("0.00")

        # Beneficiário - DataJud não expõe diretamente (sigilo)
        # Usar a classe processual + assunto como identificação
        beneficiario = classe_nome or "Não informado"
        if assuntos:
            beneficiario = f"{classe_nome} - {assuntos[0]}" if classe_nome else assuntos[0]

        # CPF/CNPJ não é exposto pela API pública do DataJud
        cpf_cnpj = "00000000000"

        return PrecatorioExtraido(
            numero_processo=self._formatar_numero_cnj(numero),
            cpf_cnpj=cpf_cnpj,
            beneficiario=beneficiario,
            valor=valor,
            tribunal=tribunal_nome,
            vara=vara,
            data_publicacao=data_pub,
            classe=classe_nome,
            assuntos=assuntos,
            grau=grau,
        )

    def _formatar_numero_cnj(self, numero: str) -> str:
        """
        Formata número de processo no padrão CNJ: NNNNNNN-DD.AAAA.J.TR.OOOO
        Input: 00008323520184013202 (20 dígitos)
        Output: 0000832-35.2018.4.01.3202
        """
        num = re.sub(r"\D", "", numero)
        if len(num) == 20:
            return (
                f"{num[:7]}-{num[7:9]}.{num[9:13]}.{num[13]}.{num[14:16]}.{num[16:]}"
            )
        return numero  # retorna como veio se não tiver 20 dígitos

    async def buscar(self, termo: str) -> list[PrecatorioExtraido]:
        """Executa a busca real na API do DataJud."""
        query = self._build_query(termo)

        headers = {
            "Authorization": f"APIKey {DATAJUD_API_KEY}",
            "Content-Type": "application/json",
        }

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                logger.info(
                    "DataJud: POST %s | termo='%s'", self.endpoint, termo
                )
                resp = await client.post(
                    self.endpoint, json=query, headers=headers
                )
                resp.raise_for_status()
                data = resp.json()

            hits = data.get("hits", {}).get("hits", [])
            total = data.get("hits", {}).get("total", {})
            total_value = total.get("value", 0) if isinstance(total, dict) else total

            logger.info(
                "DataJud: %d hit(s) retornado(s) (total: %s) para '%s' no %s",
                len(hits),
                total_value,
                termo,
                self.tribunal,
            )

            resultados = []
            for hit in hits:
                try:
                    resultado = self._parse_resultado(hit)
                    resultados.append(resultado)
                except Exception as e:
                    logger.warning("DataJud: Erro ao parsear hit: %s", e)
                    continue

            return resultados

        except httpx.HTTPStatusError as e:
            logger.error(
                "DataJud: Erro HTTP %d ao buscar no %s: %s",
                e.response.status_code,
                self.tribunal,
                e.response.text[:200],
            )
            raise ValueError(
                f"Erro ao consultar o tribunal {self.tribunal}: "
                f"Status {e.response.status_code}"
            )
        except httpx.RequestError as e:
            logger.error(
                "DataJud: Erro de conexão ao buscar no %s: %s",
                self.tribunal,
                str(e),
            )
            raise ValueError(
                f"Erro de conexão com o DataJud ao consultar {self.tribunal}. "
                f"Verifique sua conexão com a internet."
            )


# ──────────────────────────────────────────────────────────────────────
# Registro de estratégias: cada tribunal mapeia para DataJudStrategy
# ──────────────────────────────────────────────────────────────────────

ESTRATEGIAS: dict[str, type[TribunalStrategy]] = {}

# Cada tribunal usa DataJudStrategy com alias diferente
# As instâncias são criadas dinamicamente no CrawlerService


class CrawlerService:
    """
    Orquestra a busca de processos judiciais nos tribunais via DataJud/CNJ.

    Uso:
        service = CrawlerService()
        resultados = await service.buscar("00008323520184013202", tribunal="TRF1")
    """

    def __init__(self):
        self._tribunais = TRIBUNAIS_DATAJUD

    @property
    def tribunais_disponiveis(self) -> list[str]:
        """Retorna lista de siglas dos tribunais suportados."""
        return list(self._tribunais.keys())

    def _get_strategy(self, tribunal: str) -> DataJudStrategy:
        """Cria a estratégia DataJud para o tribunal solicitado."""
        tribunal_upper = tribunal.upper()
        alias = self._tribunais.get(tribunal_upper)
        if not alias:
            raise ValueError(
                f"Tribunal '{tribunal}' não suportado. "
                f"Disponíveis: {', '.join(self.tribunais_disponiveis)}"
            )
        return DataJudStrategy(tribunal_upper, alias)

    async def buscar(
        self, termo: str, tribunal: str = "TRF1"
    ) -> list[PrecatorioExtraido]:
        """
        Busca processos em um tribunal via API DataJud.

        Args:
            termo: Número do processo, CPF/CNPJ ou termo de busca
            tribunal: Sigla do tribunal (ex: TRF1, TJSP, STJ)

        Returns:
            Lista de processos encontrados
        """
        strategy = self._get_strategy(tribunal)
        logger.info("Crawler: buscando '%s' no %s", termo, tribunal)

        resultados = await strategy.buscar(termo)
        logger.info("Crawler: %d resultado(s) encontrado(s)", len(resultados))
        return resultados
