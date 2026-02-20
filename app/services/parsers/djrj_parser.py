"""
DJRJParser – Parser de publicações do Diário de Justiça do Rio de Janeiro.

Extrai publicações sobre Precatórios e RPVs a partir de texto bruto de PDFs
do DJRJ, estruturando os dados em objetos tipados.

Fluxo:
  1. PDF → texto via PyMuPDF (fitz)
  2. Texto → blocos separados por NPU (número único de processo)
  3. Cada bloco → filtrado por keywords de precatório/RPV
  4. Blocos válidos → parsing de partes, advogados, tipo, alertas

Padrões do DJRJ:
  - Cabeçalho: "Página {N} da {SEÇÃO} do Diário de Justiça do Rio de Janeiro (DJRJ) de {DATA}"
  - NPU: 0000139-88.1984.8.19.0007 (padrão CNJ)
  - OAB: NOME COMPLETO (OAB/RJ-123456) ou (OAB/RJ 123456) ou (OAB/RJ123456)
  - Partes: "AUTOR X RÉU" ou "REQUERENTE X REQUERIDO" ou "EXEQUENTE X EXECUTADO"
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────
# Regex patterns compilados
# ──────────────────────────────────────────────────────────────────

# NPU – Número de Processo Unificado (padrão CNJ)
# Ex: 0070033-20.2017.8.19.0000, 0000139-88.1984.8.19.0007
RE_NPU = re.compile(
    r"\b(\d{7}-\d{2}\.\d{4}\.\d{1}\.\d{2}\.\d{4})\b"
)

# Cabeçalho de página do DJRJ
# Ex: "Página 41 da I - Administrativo do Diário de Justiça do Rio de Janeiro (DJRJ) de 11/05/2023"
RE_CABECALHO = re.compile(
    r"P[áa]gina\s+(\d+)\s+da\s+(.+?)\s+do\s+Di[áa]rio\s+de\s+Justi[çc]a\s+"
    r"do\s+Rio\s+de\s+Janeiro\s+\(DJRJ\)\s+de\s+(\d{2}/\d{2}/\d{4})",
    re.IGNORECASE,
)

# OAB do Rio de Janeiro (vários formatos encontrados nos PDFs)
# Ex: AMANDA ALMEIDA (OAB/RJ-198878), JOAO SILVA (OAB/RJ 060778), (OAB/RJ123456)
RE_OAB = re.compile(
    r"([A-ZÀ-Ú][A-ZÀ-Ú\s.]+?)\s*"          # Nome do advogado (uppercase)
    r"\(OAB/([A-Z]{2})[- ]?(\d{3,6})\)",      # (OAB/UF-NUMERO) ou (OAB/UF NUMERO)
    re.IGNORECASE,
)

# Advogado explícito: "Advogado:", "Adv.:", "Procurador:", "Defensor:" etc.
RE_ADVOGADO_EXPLICITO = re.compile(
    r"(?:Advogad[oa]s?|Adv\.?|Proc(?:urador)?\.?(?:a)?|Defensor\.?(?:a)?)"
    r"\.?:?\s*([A-ZÀ-Ú][A-ZÀ-Ú\s.]+?\s*\(OAB/[A-Z]{2}[- ]?\d{3,6}\))",
    re.IGNORECASE,
)

# Valor monetário em Reais
# Ex: R$ 1.234.567,89  ou  R$500,00  ou  R$ 1.234,56
RE_VALOR = re.compile(
    r"R\$\s*([\d]{1,3}(?:\.[\d]{3})*,\d{2})",
)

# Separadores de partes (vs/x/versus entre autor e réu)
# Captura: "NOME_AUTOR X NOME_REU" ou "NOME_AUTOR VS NOME_REU"
RE_PARTES_SEPARADOR = re.compile(
    r"^(.+?)\s+[XxVv][Ss]?\.?\s+(.+?)$",
    re.MULTILINE,
)

# Padrões de papel processual explícito
# Captura o nome até o próximo label processual, advogado, OAB, ou fim de linha
_STOP_LABEL = (
    r"(?=\s*(?:Advogad[oa]|R[ée]u|R[ée]:|Requerido|Requerida|Executado|Executada|"
    r"Autor|Autora|Exequente|Impetrado|Embargado|Apelado|Reclamado|Vistos|"
    r"Trata-se|Cuida-se|Determina|Defiro|INSS|Estado d|Munic[íi]pio|Uni[ãa]o)"
    r"|\n|$)"
)
RE_AUTOR = re.compile(
    r"(?:Autor|Autora|Requerente|Exequente|Impetrante|Embargante|Apelante|Reclamante)"
    rf"s?\s*:?\s*(.+?){_STOP_LABEL}",
    re.IGNORECASE,
)
RE_REU = re.compile(
    r"(?:R[ée]u|R[ée]:|Requerido|Requerida|Executado|Executada|Impetrado|"
    r"Embargado|Apelado|Reclamado)"
    rf"s?\s*:?\s*(.+?){_STOP_LABEL}",
    re.IGNORECASE,
)

# Keywords que ativam a captura (bloco só é extraído se contiver alguma)
KEYWORDS_PRECATORIO = [
    "precatório", "precatorio",
    "rpv",
    "requisição de pequeno valor", "requisicao de pequeno valor",
    "pagamento",
    "cálculos", "calculos",
    "concordância", "concordancia",
    "ordem cronológica", "ordem cronologica",
    "ofício requisitório", "oficio requisitorio",
    "expeça-se", "expeca-se",
]

# Palavras-chave para classificação: PRECATÓRIO vs RPV
KEYWORDS_RPV = [
    "rpv", "requisição de pequeno valor", "requisicao de pequeno valor",
    "expeça-se rpv", "expeca-se rpv", "pequeno valor",
]
KEYWORDS_PRECATORIO_TIPO = [
    "precatório", "precatorio", "ofício precatório", "oficio precatorio",
    "ordem cronológica", "ordem cronologica",
]

# Alertas jurídicos
KEYWORDS_ALERTA = [
    "lei estadual nº 7.781/17", "lei estadual n 7.781/17",
    "lei estadual 7.781", "modulação temporal", "modulacao temporal",
    "suspensão", "suspensao", "sobrestamento",
    "tema 1.178", "tema 1178", "irdr",
    "prioridade", "idoso", "doença grave", "doenca grave",
    "compensação", "compensacao", "sequestro",
    "cessão de crédito", "cessao de credito",
    "impugnação", "impugnacao",
    "prescrição", "prescricao",
    "destaque de honorários", "destaque de honorarios",
    "tema 810", "tema 1.170", "tema 1170",
]


# ──────────────────────────────────────────────────────────────────
# Estruturas de dados
# ──────────────────────────────────────────────────────────────────

@dataclass
class PartesProcessuais:
    """Partes identificadas em uma publicação."""
    autor: str = ""
    reu: str = ""
    advogados: list[str] = field(default_factory=list)


@dataclass
class PublicacaoDJRJ:
    """Uma publicação extraída do DJRJ sobre precatório/RPV."""
    npu: str
    tribunal: str = "TJRJ"
    data_publicacao: str | None = None
    secao_diario: str | None = None
    pagina: int | None = None
    partes: PartesProcessuais = field(default_factory=PartesProcessuais)
    conteudo_completo: str = ""
    tipo_detectado: str = ""    # "PRECATÓRIO" ou "RPV"
    alerta_juridico: bool = False
    alertas_detalhes: list[str] = field(default_factory=list)
    valor_extraido: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Converte para dicionário JSON-serializável."""
        return {
            "npu": self.npu,
            "tribunal": self.tribunal,
            "data_publicacao": self.data_publicacao,
            "secao_diario": self.secao_diario,
            "pagina": self.pagina,
            "partes": {
                "autor": self.partes.autor,
                "reu": self.partes.reu,
                "advogados": self.partes.advogados,
            },
            "conteudo_completo": self.conteudo_completo,
            "tipo_detectado": self.tipo_detectado,
            "alerta_juridico": self.alerta_juridico,
            "alertas_detalhes": self.alertas_detalhes,
            "valor_extraido": self.valor_extraido,
        }


# ──────────────────────────────────────────────────────────────────
# Parser principal
# ──────────────────────────────────────────────────────────────────

class DJRJParser:
    """
    Parser de publicações do Diário de Justiça do Rio de Janeiro (DJRJ).

    Extrai publicações sobre Precatórios e RPVs a partir de:
      - Arquivo PDF (usa PyMuPDF/fitz para extração de texto)
      - Texto bruto (string)

    Exemplo:
        parser = DJRJParser()
        resultados = parser.parse_pdf("diario_2023_05_11.pdf")
        for pub in resultados:
            print(pub.to_dict())
    """

    def __init__(self):
        self._keywords = [kw.lower() for kw in KEYWORDS_PRECATORIO]

    # ──── API pública ────────────────────────────────────────────

    def parse_pdf(self, caminho_pdf: str | Path) -> list[PublicacaoDJRJ]:
        """
        Extrai publicações de precatório/RPV de um arquivo PDF do DJRJ.

        Args:
            caminho_pdf: Caminho para o arquivo PDF

        Returns:
            Lista de PublicacaoDJRJ encontradas
        """
        caminho = Path(caminho_pdf)
        if not caminho.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

        logger.info("DJRJParser: Processando PDF %s", caminho.name)

        texto = self._extrair_texto_pdf(caminho)
        return self.parse_texto(texto)

    def parse_texto(self, texto: str) -> list[PublicacaoDJRJ]:
        """
        Extrai publicações de precatório/RPV de texto bruto do DJRJ.

        Args:
            texto: Texto completo do diário (pode ser de múltiplas páginas)

        Returns:
            Lista de PublicacaoDJRJ encontradas
        """
        if not texto or not texto.strip():
            return []

        # 1. Extrair metadados do cabeçalho (data, seção)
        meta = self._extrair_metadados_cabecalho(texto)

        # 2. Dividir texto em blocos por NPU
        blocos = self._dividir_em_blocos(texto)
        logger.info(
            "DJRJParser: %d bloco(s) com NPU identificado(s)", len(blocos)
        )

        # 3. Filtrar e parsear cada bloco
        publicacoes = []
        for npu, conteudo, pagina in blocos:
            if not self._contem_keyword(conteudo):
                continue

            pub = self._parsear_bloco(npu, conteudo, pagina, meta)
            publicacoes.append(pub)

        logger.info(
            "DJRJParser: %d publicação(ões) de precatório/RPV extraída(s)",
            len(publicacoes),
        )
        return publicacoes

    # ──── Extração de texto leve (por página) ────────────────────

    def extrair_texto_paginas(self, caminho_pdf: str | Path) -> list[dict]:
        """
        Extrai texto bruto de cada página do PDF, sem parsing de NPU/partes.

        Retorna lista de dicts: [{pagina: int, texto: str}, ...]
        Usado pelo KeywordMatcher para análise rápida de keywords.
        """
        caminho = Path(caminho_pdf)
        if not caminho.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {caminho}")

        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError(
                "PyMuPDF não instalado. Instale com: pip install PyMuPDF"
            )

        paginas = []
        with fitz.open(str(caminho)) as doc:
            for num_pagina, pagina in enumerate(doc, start=1):
                texto = pagina.get_text("text")
                if texto and texto.strip():
                    paginas.append({"pagina": num_pagina, "texto": texto.strip()})

        logger.info(
            "DJRJParser: extrair_texto_paginas: %d página(s) com texto em %s",
            len(paginas), caminho.name,
        )
        return paginas

    def extrair_texto_string(self, texto: str) -> list[dict]:
        """
        Divide texto bruto (de upload/colar) em páginas usando cabeçalhos
        do DJRJ ou como página única se não houver cabeçalhos.

        Retorna lista de dicts: [{pagina: int, texto: str}, ...]
        """
        if not texto or not texto.strip():
            return []

        # Tentar dividir por cabeçalhos do DJRJ
        cabecalhos = list(RE_CABECALHO.finditer(texto))
        if cabecalhos:
            paginas = []
            for i, match in enumerate(cabecalhos):
                num_pagina = int(match.group(1))
                inicio = match.start()
                fim = cabecalhos[i + 1].start() if i + 1 < len(cabecalhos) else len(texto)
                trecho = texto[inicio:fim].strip()
                if trecho:
                    paginas.append({"pagina": num_pagina, "texto": trecho})
            return paginas

        # Sem cabeçalhos: tratar como página única
        return [{"pagina": 1, "texto": texto.strip()}]

    # ──── Extração de texto do PDF ───────────────────────────────

    def _extrair_texto_pdf(self, caminho: Path) -> str:
        """Extrai texto completo do PDF usando PyMuPDF (fitz)."""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError(
                "PyMuPDF não instalado. Instale com: pip install PyMuPDF"
            )

        texto_paginas = []
        with fitz.open(str(caminho)) as doc:
            total_paginas = len(doc)
            logger.info("DJRJParser: PDF com %d página(s)", total_paginas)

            for num_pagina, pagina in enumerate(doc, start=1):
                texto_pg = pagina.get_text("text")
                # Inserir marcador de página para rastreabilidade
                texto_paginas.append(
                    f"\n===PAGINA_{num_pagina}===\n{texto_pg}"
                )

        return "\n".join(texto_paginas)

    # ──── Extração de metadados do cabeçalho ────────────────────

    def _extrair_metadados_cabecalho(self, texto: str) -> dict:
        """
        Extrai data de publicação e seção do cabeçalho do DJRJ.

        Padrão: "Página X da SEÇÃO do Diário de Justiça do Rio de Janeiro (DJRJ) de DD/MM/AAAA"
        """
        meta: dict[str, Any] = {
            "data_publicacao": None,
            "secao_diario": None,
            "paginas_cabecalho": {},  # pagina_num -> secao
        }

        for match in RE_CABECALHO.finditer(texto):
            pagina = int(match.group(1))
            secao = match.group(2).strip()
            data_str = match.group(3).strip()

            meta["paginas_cabecalho"][pagina] = secao

            # Usa a primeira data encontrada
            if meta["data_publicacao"] is None:
                try:
                    dt = datetime.strptime(data_str, "%d/%m/%Y")
                    meta["data_publicacao"] = dt.strftime("%Y-%m-%d")
                except ValueError:
                    meta["data_publicacao"] = data_str

            # Usa a primeira seção encontrada como padrão
            if meta["secao_diario"] is None:
                meta["secao_diario"] = secao

        return meta

    # ──── Divisão do texto em blocos por NPU ────────────────────

    def _dividir_em_blocos(self, texto: str) -> list[tuple[str, str, int | None]]:
        """
        Divide o texto em blocos, cada um associado a um NPU.

        Returns:
            Lista de tuplas (npu, conteudo_do_bloco, pagina_aproximada)
        """
        # Encontrar todas as posições de NPU no texto
        matches = list(RE_NPU.finditer(texto))
        if not matches:
            return []

        # Encontrar marcadores de página
        paginas_pos = {}
        for m in re.finditer(r"===PAGINA_(\d+)===", texto):
            paginas_pos[m.start()] = int(m.group(1))

        blocos = []
        for i, match in enumerate(matches):
            npu = match.group(1)
            inicio = match.start()

            # Fim do bloco = início do próximo NPU ou fim do texto
            if i + 1 < len(matches):
                fim = matches[i + 1].start()
            else:
                fim = len(texto)

            conteudo = texto[inicio:fim].strip()

            # Determinar página aproximada
            pagina = None
            for pos in sorted(paginas_pos.keys(), reverse=True):
                if pos <= inicio:
                    pagina = paginas_pos[pos]
                    break

            blocos.append((npu, conteudo, pagina))

        return blocos

    # ──── Filtro por keywords ───────────────────────────────────

    def _contem_keyword(self, texto: str) -> bool:
        """Verifica se o bloco contém alguma keyword de precatório/RPV."""
        texto_lower = texto.lower()
        return any(kw in texto_lower for kw in self._keywords)

    # ──── Parsing de um bloco individual ────────────────────────

    def _parsear_bloco(
        self,
        npu: str,
        conteudo: str,
        pagina: int | None,
        meta: dict,
    ) -> PublicacaoDJRJ:
        """Parseia um bloco de texto em uma PublicacaoDJRJ estruturada."""

        # Sanitizar conteúdo
        conteudo_limpo = self._sanitizar(conteudo)

        # Extrair partes
        partes = self._extrair_partes(conteudo_limpo)

        # Classificar tipo: PRECATÓRIO vs RPV
        tipo = self._classificar_tipo(conteudo_limpo)

        # Verificar alertas jurídicos
        alerta, alertas_detalhes = self._verificar_alertas(conteudo_limpo)

        # Determinar seção baseada na página
        secao = meta.get("secao_diario")
        if pagina and "paginas_cabecalho" in meta:
            cabecalhos = meta["paginas_cabecalho"]
            for pg in sorted(cabecalhos.keys(), reverse=True):
                if pg <= pagina:
                    secao = cabecalhos[pg]
                    break

        # Extrair valor monetário
        valor = self._extrair_valor(conteudo_limpo)

        return PublicacaoDJRJ(
            npu=npu,
            tribunal="TJRJ",
            data_publicacao=meta.get("data_publicacao"),
            secao_diario=secao,
            pagina=pagina,
            partes=partes,
            conteudo_completo=conteudo_limpo,
            tipo_detectado=tipo,
            alerta_juridico=alerta,
            alertas_detalhes=alertas_detalhes,
            valor_extraido=valor,
        )

    # ──── Sanitização ───────────────────────────────────────────

    def _sanitizar(self, texto: str) -> str:
        """Remove quebras de linha desnecessárias, espaços duplos, marcadores."""
        # Remover marcadores de página internos
        texto = re.sub(r"===PAGINA_\d+===", "", texto)
        # Preservar quebras de linha antes de labels processuais importantes
        labels = (
            r"(?:Autor|Autora|Requerente|Exequente|Impetrante|R[ée]u|R[ée]:|"
            r"Requerido|Requerida|Executado|Executada|Advogad[oa]|"
            r"Vistos|Trata-se|Cuida-se|Determina|Defiro)"
        )
        texto = re.sub(rf"\n(?={labels})", "\n", texto)
        # Substituir quebras de linha simples por espaço (mas preservar duplas e labels)
        texto = re.sub(r"\n{3,}", "\n\n", texto)
        texto = re.sub(r"(?<!\n)\n(?!\n)(?!" + labels + r")", " ", texto)
        # Remover espaços duplos
        texto = re.sub(r"  +", " ", texto)
        # Limpar espaços no início/fim de cada linha
        linhas = [l.strip() for l in texto.split("\n")]
        texto = "\n".join(l for l in linhas if l)
        return texto.strip()

    # ──── Extração de partes processuais ────────────────────────

    def _extrair_partes(self, texto: str) -> PartesProcessuais:
        """Extrai autor, réu e advogados do bloco de texto."""
        partes = PartesProcessuais()

        # 1. Tentar extrair advogados explícitos primeiro
        advogados = set()

        # Formato: "Advogado: NOME (OAB/XX-NNNNNN)"
        for m in RE_ADVOGADO_EXPLICITO.finditer(texto):
            advogados.add(m.group(1).strip())

        # Formato genérico: "NOME (OAB/XX-NNNNNN)" em qualquer posição
        for m in RE_OAB.finditer(texto):
            nome = m.group(1).strip()
            uf = m.group(2).upper()
            numero = m.group(3)
            # Reconstruir formato padronizado
            advogados.add(f"{nome} (OAB/{uf}-{numero})")

        partes.advogados = sorted(advogados)

        # 2. Tentar extrair partes por label explícito
        m_autor = RE_AUTOR.search(texto)
        if m_autor:
            partes.autor = self._limpar_nome_parte(m_autor.group(1))

        m_reu = RE_REU.search(texto)
        if m_reu:
            partes.reu = self._limpar_nome_parte(m_reu.group(1))

        # 3. Se não encontrou por label, tentar pelo separador X/VS
        if not partes.autor or not partes.reu:
            self._extrair_partes_por_separador(texto, partes)

        # 4. Se ainda não tem réu, tentar detectar INSS/Estado/Município
        if not partes.reu:
            partes.reu = self._detectar_ente_publico(texto)

        return partes

    def _extrair_partes_por_separador(
        self, texto: str, partes: PartesProcessuais
    ) -> None:
        """
        Tenta extrair partes pelo padrão "AUTOR X RÉU" ou "AUTOR VS RÉU".
        Analisa as primeiras linhas do bloco onde esse padrão aparece.
        """
        # Pegar as primeiras 5 linhas (onde geralmente estão as partes)
        linhas = texto.split("\n")[:8]
        texto_inicio = " ".join(linhas)

        # Procurar padrão "NOME X NOME" ou "NOME VS NOME"
        m = re.search(
            r"([A-ZÀ-Ú][A-ZÀ-Ú\s.]+?)\s+[Xx]\s+([A-ZÀ-Ú][A-ZÀ-Ú\s.]+?)(?:\s|$|-|\.)",
            texto_inicio,
        )
        if m:
            if not partes.autor:
                partes.autor = self._limpar_nome_parte(m.group(1))
            if not partes.reu:
                partes.reu = self._limpar_nome_parte(m.group(2))

    def _detectar_ente_publico(self, texto: str) -> str:
        """Detecta entidades públicas comuns mencionadas no texto."""
        entes = [
            (r"INSS\s*[-–]?\s*INSTITUTO NACIONAL DO SEGURO SOCIAL", "INSS - INSTITUTO NACIONAL DO SEGURO SOCIAL"),
            (r"\bINSS\b", "INSS"),
            (r"ESTADO DO RIO DE JANEIRO", "ESTADO DO RIO DE JANEIRO"),
            (r"MUNIC[ÍI]PIO D[OEA]\s+([A-ZÀ-Ú\s]+)", None),  # Captura dinâmica
            (r"UNI[ÃA]O FEDERAL", "UNIÃO FEDERAL"),
            (r"FAZENDA P[ÚU]BLICA", "FAZENDA PÚBLICA"),
            (r"FAZENDA NACIONAL", "FAZENDA NACIONAL"),
        ]
        for pattern, nome_fixo in entes:
            m = re.search(pattern, texto, re.IGNORECASE)
            if m:
                if nome_fixo:
                    return nome_fixo
                return m.group(0).strip().upper()
        return ""

    def _limpar_nome_parte(self, nome: str) -> str:
        """Limpa e normaliza nome de parte processual."""
        # Remover OABs do nome da parte
        nome = re.sub(r"\(OAB/[A-Z]{2}[- ]?\d{3,6}\)", "", nome)
        # Remover labels comuns
        nome = re.sub(
            r"^(Autor|Autora|Réu|Ré|Requerente|Requerido|Requerida|"
            r"Exequente|Executado|Executada|Advogado|Advogada)s?\s*:?\s*",
            "",
            nome,
            flags=re.IGNORECASE,
        )
        # Limpar espaços e caracteres
        nome = re.sub(r"\s+", " ", nome).strip()
        nome = nome.strip("- .,;:")
        return nome

    # ──── Classificação: PRECATÓRIO vs RPV ──────────────────────

    def _classificar_tipo(self, texto: str) -> str:
        """
        Classifica a publicação como PRECATÓRIO ou RPV.

        Prioridade:
          1. Se menciona explicitamente RPV → "RPV"
          2. Se menciona precatório → "PRECATÓRIO"
          3. Fallback → "PRECATÓRIO" (mais comum em diários)
        """
        texto_lower = texto.lower()

        score_rpv = sum(1 for kw in KEYWORDS_RPV if kw in texto_lower)
        score_prec = sum(1 for kw in KEYWORDS_PRECATORIO_TIPO if kw in texto_lower)

        if score_rpv > score_prec:
            return "RPV"
        if score_prec > 0:
            return "PRECATÓRIO"
        # Fallback: se passou pelo filtro de keywords, é precatório
        return "PRECATÓRIO"

    # ──── Extração de valor monetário ────────────────────────

    def _extrair_valor(self, texto: str) -> str | None:
        """
        Extrai o maior valor monetário (R$) encontrado no texto.

        Retorna o valor formatado como string (ex: "R$ 1.234.567,89") ou None.
        """
        matches = RE_VALOR.findall(texto)
        if not matches:
            return None

        def _parse_valor(v: str) -> float:
            """Converte '1.234.567,89' → 1234567.89"""
            return float(v.replace(".", "").replace(",", "."))

        # Retorna o maior valor encontrado
        maior = max(matches, key=_parse_valor)
        return f"R$ {maior}"

    # ──── Verificação de alertas jurídicos ──────────────────────

    def _verificar_alertas(self, texto: str) -> tuple[bool, list[str]]:
        """
        Verifica se o texto contém termos que geram alerta jurídico.

        Returns:
            (alerta_ativo, lista_de_alertas_encontrados)
        """
        texto_lower = texto.lower()
        alertas = []

        for kw in KEYWORDS_ALERTA:
            if kw.lower() in texto_lower:
                alertas.append(kw)

        return (len(alertas) > 0, alertas)
