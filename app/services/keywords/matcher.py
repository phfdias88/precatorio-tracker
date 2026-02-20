"""
KeywordMatcher — Motor de detecção de DESPACHOS JUDICIAIS que ordenam
a expedição de Precatórios e RPVs em Diários de Justiça brasileiros.

SHIFT LEFT: O objetivo NÃO é capturar precatórios já expedidos/formados,
mas sim o MOMENTO DA ORIGINAÇÃO — o despacho judicial que ordena a expedição.
Isso permite chegar antes da concorrência.

─────────────────────────────────────────────────────────────
ESTRATÉGIA:
  1. TRIGGER PHRASES (frases de gatilho): Verbos imperativos e locuções
     judiciais que indicam ORDEM de expedição
  2. EXCLUSION FILTER (filtro negativo): Descarta textos onde o processo
     JÁ É um precatório formado (classe "Precatório", sufixo ".PJ", etc.)
  3. PRIORITY SCORING: Alta prioridade para despachos de expedição,
     baixa prioridade para menções genéricas
─────────────────────────────────────────────────────────────

Uso:
    from app.services.keywords.matcher import KeywordMatcher

    matcher = KeywordMatcher()
    resultado = matcher.match_all("... Expeça-se ofício requisitório ...")
    # [MatchResult(has_match=True, matched_term="expeça-se ofício requisitório",
    #   category="TRIGGER", priority="HIGH", ...)]
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Sequence


# ────────────────────────────────────────────────────────────
#  Normalização de texto
# ────────────────────────────────────────────────────────────

def normalize_text(text: str) -> str:
    """
    Remove acentos/diacríticos e converte para minúsculas.
    Útil para comparação tolerante a variações de digitação e OCR.
    """
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    sem_acento = "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn")
    return sem_acento.lower()


# ────────────────────────────────────────────────────────────
#  Resultado de match
# ────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class MatchResult:
    """Resultado de uma detecção de keyword."""
    has_match: bool
    matched_term: str = ""
    context_snippet: str = ""
    category: str = ""
    priority: str = ""     # HIGH, MEDIUM, LOW
    start: int = -1
    end: int = -1

    def to_dict(self) -> dict:
        return {
            "has_match": self.has_match,
            "matched_term": self.matched_term,
            "context_snippet": self.context_snippet,
            "category": self.category,
            "priority": self.priority,
            "start": self.start,
            "end": self.end,
        }


NO_MATCH = MatchResult(has_match=False)


# ────────────────────────────────────────────────────────────
#  Configuração de keywords com regex compilados
# ────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class KeywordRule:
    """Regra individual de keyword."""
    label: str           # Nome canônico do termo
    pattern: re.Pattern  # Regex compilado
    category: str        # TRIGGER, RPV, CESSAO, ART100, ALERT, FINANCIAL
    priority: str        # HIGH, MEDIUM, LOW


def _compile(pattern: str, flags: int = re.IGNORECASE) -> re.Pattern:
    return re.compile(pattern, flags)


# ════════════════════════════════════════════════════════════
#  TRIGGER PHRASES — Frases de gatilho (despachos de expedição)
#  Prioridade ALTA: verbos imperativos que ordenam expedição
# ════════════════════════════════════════════════════════════

# --- "Expeça-se ofício requisitório" (a frase mais importante) ---
_RE_EXPECASSE_OFICIO_REQ = _compile(
    r"\b"
    r"expe[cç]a[\s-]*se"
    r"\s+(?:o\s+)?of[ií]cio\s+requisit[oó]ri[oa]"
)

# --- "Expeça-se precatório" ---
_RE_EXPECASSE_PRECATORIO = _compile(
    r"\b"
    r"expe[cç]a[\s-]*se"
    r"\s+(?:o\s+)?(?:of[ií]cio\s+)?precat[oó]ri[oa]"
)

# --- "Expeça-se RPV / OPV" ---
_RE_EXPECASSE_RPV = _compile(
    r"\b"
    r"expe[cç]a[\s-]*se"
    r"\s+(?:o\s+)?(?:of[ií]cio\s+)?(?:R\.?\s*P\.?\s*V\.?|O\.?\s*P\.?\s*V\.?)"
)

# --- "Expedir competente precatório" ---
_RE_EXPEDIR_COMPETENTE_PREC = _compile(
    r"\b"
    r"expedir\s+(?:o\s+)?competente\s+precat[oó]ri[oa]"
)

# --- "Expedir competente requisitório" ---
_RE_EXPEDIR_COMPETENTE_REQ = _compile(
    r"\b"
    r"expedir\s+(?:o\s+)?competente\s+requisit[oó]ri[oa]"
)

# --- "Expedir precatório" ---
_RE_EXPEDIR_PRECATORIO = _compile(
    r"\b"
    r"expedir\s+(?:o\s+)?precat[oó]ri[oa]"
)

# --- "Expedir RPV" ---
_RE_EXPEDIR_RPV = _compile(
    r"\b"
    r"expedir\s+(?:o\s+)?R\.?\s*P\.?\s*V\.?"
)

# --- "Expedir OPV" ---
_RE_EXPEDIR_OPV = _compile(
    r"\b"
    r"expedir\s+(?:o\s+)?O\.?\s*P\.?\s*V\.?"
)

# --- "Expedição de precatório" ---
_RE_EXPEDICAO_PRECATORIO = _compile(
    r"\b"
    r"expedi[cç][aã]o\s+(?:de\s+|do\s+)?precat[oó]ri[oa]"
)

# --- "Expedição de RPV" ---
_RE_EXPEDICAO_RPV = _compile(
    r"\b"
    r"expedi[cç][aã]o\s+(?:de\s+|do\s+)?R\.?\s*P\.?\s*V\.?"
)

# --- "Expedição de OPV" ---
_RE_EXPEDICAO_OPV = _compile(
    r"\b"
    r"expedi[cç][aã]o\s+(?:de\s+|do\s+)?O\.?\s*P\.?\s*V\.?"
)

# --- "Ofício requisitório" (forma isolada — indica contexto de expedição) ---
_RE_OFICIO_REQUISITORIO = _compile(
    r"\b"
    r"of[ií]cio\s+requisit[oó]ri[oa]"
)


# ════════════════════════════════════════════════════════════
#  RPV / OPV — Termos relacionados a Requisição de Pequeno Valor
# ════════════════════════════════════════════════════════════

# --- "RPV" (sigla, com/sem pontos) ---
_RE_RPV = _compile(
    r"\b"
    r"R\.?\s*P\.?\s*V\.?"
    r"\b"
)

# --- "OPV" (Obrigação de Pequeno Valor) ---
_RE_OPV = _compile(
    r"\b"
    r"O\.?\s*P\.?\s*V\.?"
    r"\b"
)

# --- "Obrigação de pequeno valor" ---
_RE_OBRIGACAO_PEQUENO_VALOR = _compile(
    r"\b"
    r"obriga[cç][aã]o\s+de\s+pequeno\s+valor"
)

# --- "Requisição de pequeno valor" ---
_RE_REQUISICAO_PEQUENO_VALOR = _compile(
    r"\b"
    r"requisi[cç][aã]o\s+de\s+pequeno\s+valor"
)


# ════════════════════════════════════════════════════════════
#  RENÚNCIA — Termos de renúncia ao excedente
# ════════════════════════════════════════════════════════════

# --- "Renúncia RPV" ---
_RE_RENUNCIA_RPV = _compile(
    r"\b"
    r"ren[uú]ncia\s+(?:ao?\s+)?R\.?\s*P\.?\s*V\.?"
)

# --- "Renúncia ao excedente RPV" ---
_RE_RENUNCIA_EXCEDENTE_RPV = _compile(
    r"\b"
    r"ren[uú]ncia\s+ao\s+excedente\s+(?:do?\s+)?R\.?\s*P\.?\s*V\.?"
)

# --- "Renúncia ao excedente OPV" ---
_RE_RENUNCIA_EXCEDENTE_OPV = _compile(
    r"\b"
    r"ren[uú]ncia\s+ao\s+excedente\s+(?:do?\s+)?O\.?\s*P\.?\s*V\.?"
)


# ════════════════════════════════════════════════════════════
#  CESSÃO DE CRÉDITO — Transferência de créditos
# ════════════════════════════════════════════════════════════

# --- "Cessão de crédito precatório" ---
_RE_CESSAO_CREDITO_PREC = _compile(
    r"\b"
    r"cess[aã]o\s+de\s+cr[eé]dito\s+(?:de\s+)?precat[oó]ri[oa]"
)

# --- "Cessão de crédito ofício requisitório" ---
_RE_CESSAO_CREDITO_OFICIO = _compile(
    r"\b"
    r"cess[aã]o\s+de\s+cr[eé]dito\s+(?:de\s+)?of[ií]cio\s+requisit[oó]ri[oa]"
)

# --- "Cessão de crédito" (genérico) ---
_RE_CESSAO_CREDITO = _compile(
    r"\b"
    r"cess[aã]o\s+de\s+cr[eé]dito"
)


# ════════════════════════════════════════════════════════════
#  ARTIGO 100 — Referência constitucional de precatórios
# ════════════════════════════════════════════════════════════

# "Artigo 100 da Constituição" (e variações)
_RE_ARTIGO_100 = _compile(
    r"\b"
    r"art(?:igo)?\.?\s*100"
    r"\s+d[ao]\s+"
    r"(?:"
    r"constitui[cç][aã]o(?:\s+federal)?"
    r"|C\.?\s*F\.?"
    r"|rep[uú]blica"
    r"|carta(?:\s+(?:magna|de\s+(?:19)?88))?"
    r")"
)


# ════════════════════════════════════════════════════════════
#  ALERTAS JURÍDICOS — Termos de alerta/acompanhamento
# ════════════════════════════════════════════════════════════

_RE_LEI_ESTADUAL = _compile(
    r"\blei\s+estadual\s+(?:n[º°.ºo]?\s*)?7\.?781(?:/17)?\b"
)

_RE_MODULACAO = _compile(
    r"\bmodula[cç][aã]o\s+temporal\b"
)

_RE_SUSPENSAO = _compile(
    r"\b(?:suspens[aã]o|sobrestamento)\b"
)

_RE_TEMAS = _compile(
    r"\b(?:tema\s+(?:n[º°.ºo]?\s*)?(?:1\.?178|810|1\.?170)|irdr)\b"
)

_RE_PRIORIDADE = _compile(
    r"\b(?:prioridade|idoso|doen[cç]a\s+grave|natureza\s+aliment[aá]r)\b"
)

_RE_COMPENSACAO = _compile(
    r"\b(?:compensa[cç][aã]o|sequestro)\b"
)

_RE_IMPUGNACAO = _compile(
    r"\b(?:impugna[cç][aã]o|prescri[cç][aã]o)\b"
)

_RE_HONORARIOS = _compile(
    r"\b(?:destaque\s+de\s+honor[aá]rios|honor[aá]rios\s+(?:advocat[ií]cios|contratua[li]s|sucumb[eê]ncia[li]s))\b"
)

_RE_SUPERPREFERENCIA = _compile(
    r"\b(?:superprefer[eê]ncia|prefer[eê]ncia\s+especial)\b"
)


# ════════════════════════════════════════════════════════════
#  VALORES MONETÁRIOS
# ════════════════════════════════════════════════════════════

_RE_VALOR_MONETARIO = _compile(
    r"R\$\s*[\d]{1,3}(?:\.[\d]{3})*,\d{2}"
)


# ════════════════════════════════════════════════════════════
#  FILTROS DE EXCLUSÃO — Sinais de precatório JÁ FORMADO
#  Se qualquer destes padrões for encontrado, a página é
#  marcada como BAIXA prioridade ou descartada
# ════════════════════════════════════════════════════════════

# Classe judicial "Precatório" (o processo É um precatório, não um despacho)
_RE_EXCL_CLASSE_PRECATORIO = _compile(
    r"(?:"
    r"classe\s*(?:judicial)?[\s:]+precat[oó]ri[oa]"         # Classe: Precatório
    r"|tipo\s+de\s+a[cç][aã]o[\s:]+precat[oó]ri[oa]"       # Tipo de Ação: Precatório
    r"|a[cç][aã]o[\s:]+precat[oó]ri[oa]\b"                  # Ação: Precatório
    r"|natureza[\s:]+precat[oó]ri[oa]"                       # Natureza: Precatório
    r")"
)

# Número de processo com sufixo .PJ (precatório já expedido)
_RE_EXCL_SUFIXO_PJ = _compile(
    r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\.PJ"
)

# "Precatório nº" seguido de número (referência a precatório existente)
_RE_EXCL_PREC_NUMERO = _compile(
    r"\bprecat[oó]ri[oa]\s+n[º°.ºo]\s*\d+"
)

# "Pagamento de precatório" (precatório em fase de pagamento, já formado)
_RE_EXCL_PAGAMENTO_PREC = _compile(
    r"\bpagamento\s+(?:de|do)\s+precat[oó]ri[oa]\b"
)

# "Ordem cronológica de precatórios" (lista de precatórios já expedidos)
_RE_EXCL_ORDEM_CRONOLOGICA = _compile(
    r"\bordem\s+cronol[oó]gica\s+(?:de\s+)?(?:pagamento\s+)?(?:de\s+)?precat[oó]ri[oa]s?\b"
)

EXCLUSION_PATTERNS: tuple[re.Pattern, ...] = (
    _RE_EXCL_CLASSE_PRECATORIO,
    _RE_EXCL_SUFIXO_PJ,
    _RE_EXCL_PREC_NUMERO,
    _RE_EXCL_PAGAMENTO_PREC,
    _RE_EXCL_ORDEM_CRONOLOGICA,
)


# ════════════════════════════════════════════════════════════
#  POSITIVE CONTEXT — Classes judiciais que QUEREMOS capturar
#  Cumprimento de Sentença, Execução contra Fazenda, etc.
# ════════════════════════════════════════════════════════════

_RE_POSITIVE_CONTEXT = _compile(
    r"\b(?:"
    r"cumprimento\s+de\s+senten[cç]a"
    r"|execu[cç][aã]o\s+(?:contra\s+(?:a\s+)?fazenda\s+p[uú]blica|fiscal)"
    r"|a[cç][aã]o\s+ordin[aá]ria"
    r"|a[cç][aã]o\s+de\s+cobran[cç]a"
    r"|procedimento\s+comum"
    r"|processo\s+de\s+execu[cç][aã]o"
    r")\b"
)


# ════════════════════════════════════════════════════════════
#  KEYWORDS_CONFIG: Catálogo centralizado de todas as regras
#  Ordem: mais específico → menos específico (n-grams primeiro)
# ════════════════════════════════════════════════════════════

KEYWORDS_CONFIG: tuple[KeywordRule, ...] = (
    # ══ TRIGGER — Frases de expedição (PRIORIDADE ALTA) ══════════
    KeywordRule("expeça-se ofício requisitório",  _RE_EXPECASSE_OFICIO_REQ,    "TRIGGER",  "HIGH"),
    KeywordRule("expeça-se precatório",           _RE_EXPECASSE_PRECATORIO,    "TRIGGER",  "HIGH"),
    KeywordRule("expeça-se RPV",                  _RE_EXPECASSE_RPV,           "TRIGGER",  "HIGH"),
    KeywordRule("expedir competente precatório",  _RE_EXPEDIR_COMPETENTE_PREC, "TRIGGER",  "HIGH"),
    KeywordRule("expedir competente requisitório",_RE_EXPEDIR_COMPETENTE_REQ,  "TRIGGER",  "HIGH"),
    KeywordRule("expedir precatório",             _RE_EXPEDIR_PRECATORIO,      "TRIGGER",  "HIGH"),
    KeywordRule("expedir RPV",                    _RE_EXPEDIR_RPV,             "TRIGGER",  "HIGH"),
    KeywordRule("expedir OPV",                    _RE_EXPEDIR_OPV,             "TRIGGER",  "HIGH"),
    KeywordRule("expedição de precatório",        _RE_EXPEDICAO_PRECATORIO,    "TRIGGER",  "HIGH"),
    KeywordRule("expedição de RPV",               _RE_EXPEDICAO_RPV,           "TRIGGER",  "HIGH"),
    KeywordRule("expedição de OPV",               _RE_EXPEDICAO_OPV,           "TRIGGER",  "HIGH"),
    KeywordRule("ofício requisitório",            _RE_OFICIO_REQUISITORIO,     "TRIGGER",  "HIGH"),

    # ══ RPV/OPV — Termos de pequeno valor (PRIORIDADE ALTA) ═════
    KeywordRule("obrigação de pequeno valor",     _RE_OBRIGACAO_PEQUENO_VALOR, "RPV",      "HIGH"),
    KeywordRule("requisição de pequeno valor",    _RE_REQUISICAO_PEQUENO_VALOR,"RPV",      "HIGH"),
    KeywordRule("RPV",                            _RE_RPV,                     "RPV",      "MEDIUM"),
    KeywordRule("OPV",                            _RE_OPV,                     "RPV",      "MEDIUM"),

    # ══ RENÚNCIA — Renúncia ao excedente (PRIORIDADE ALTA) ══════
    KeywordRule("renúncia ao excedente RPV",      _RE_RENUNCIA_EXCEDENTE_RPV,  "RENUNCIA", "HIGH"),
    KeywordRule("renúncia ao excedente OPV",      _RE_RENUNCIA_EXCEDENTE_OPV,  "RENUNCIA", "HIGH"),
    KeywordRule("renúncia RPV",                   _RE_RENUNCIA_RPV,            "RENUNCIA", "HIGH"),

    # ══ CESSÃO — Transferência de créditos (PRIORIDADE MÉDIA) ═══
    KeywordRule("cessão de crédito precatório",   _RE_CESSAO_CREDITO_PREC,     "CESSAO",   "MEDIUM"),
    KeywordRule("cessão de crédito ofício req.",  _RE_CESSAO_CREDITO_OFICIO,   "CESSAO",   "MEDIUM"),
    KeywordRule("cessão de crédito",              _RE_CESSAO_CREDITO,          "CESSAO",   "MEDIUM"),

    # ══ ART100 — Referência constitucional (PRIORIDADE MÉDIA) ═══
    KeywordRule("artigo 100 da Constituição",     _RE_ARTIGO_100,              "ART100",   "MEDIUM"),

    # ══ ALERTAS — Termos de acompanhamento (PRIORIDADE BAIXA) ═══
    KeywordRule("Lei Estadual 7.781/17",          _RE_LEI_ESTADUAL,            "ALERT",    "LOW"),
    KeywordRule("modulação temporal",             _RE_MODULACAO,               "ALERT",    "LOW"),
    KeywordRule("suspensão/sobrestamento",        _RE_SUSPENSAO,               "ALERT",    "LOW"),
    KeywordRule("tema STF/STJ",                   _RE_TEMAS,                   "ALERT",    "LOW"),
    KeywordRule("prioridade",                     _RE_PRIORIDADE,              "ALERT",    "LOW"),
    KeywordRule("compensação/sequestro",          _RE_COMPENSACAO,             "ALERT",    "LOW"),
    KeywordRule("impugnação/prescrição",          _RE_IMPUGNACAO,              "ALERT",    "LOW"),
    KeywordRule("honorários",                     _RE_HONORARIOS,              "ALERT",    "LOW"),
    KeywordRule("superpreferência",               _RE_SUPERPREFERENCIA,        "ALERT",    "LOW"),

    # ══ FINANCEIRO — Valores monetários ══════════════════════════
    KeywordRule("valor monetário (R$)",           _RE_VALOR_MONETARIO,         "FINANCIAL","LOW"),
)

# ── Subconjuntos por categoria ──────────────────────────────
TRIGGER_RULES   = tuple(r for r in KEYWORDS_CONFIG if r.category == "TRIGGER")
RPV_RULES       = tuple(r for r in KEYWORDS_CONFIG if r.category == "RPV")
RENUNCIA_RULES  = tuple(r for r in KEYWORDS_CONFIG if r.category == "RENUNCIA")
CESSAO_RULES    = tuple(r for r in KEYWORDS_CONFIG if r.category == "CESSAO")
ART100_RULES    = tuple(r for r in KEYWORDS_CONFIG if r.category == "ART100")
ALERT_RULES     = tuple(r for r in KEYWORDS_CONFIG if r.category == "ALERT")
FINANCIAL_RULES = tuple(r for r in KEYWORDS_CONFIG if r.category == "FINANCIAL")

# Categorias que indicam relevância (despachos de expedição + RPV + renúncia + cessão)
RELEVANCE_RULES = TRIGGER_RULES + RPV_RULES + RENUNCIA_RULES + CESSAO_RULES + ART100_RULES

# Categorias de alta prioridade (despachos de expedição)
HIGH_PRIORITY_CATEGORIES = {"TRIGGER", "RPV", "RENUNCIA"}

# Mapeamento de compatibilidade com o sistema anterior
# PRECATORIO e RPV mapeiam para as novas categorias relevantes
RELEVANT_CATEGORIES = {"TRIGGER", "RPV", "RENUNCIA", "CESSAO", "ART100"}


# ════════════════════════════════════════════════════════════
#  KeywordMatcher
# ════════════════════════════════════════════════════════════

class KeywordMatcher:
    """
    Motor de detecção de DESPACHOS JUDICIAIS que ordenam expedição de
    Precatórios e RPVs em Diários de Justiça brasileiros.

    SHIFT LEFT: Captura o momento da originação, não o precatório pronto.

    Características:
    - Foco em frases de COMANDO (verbos imperativos): "Expeça-se", "Expedir"
    - Filtro negativo: descarta processos onde classe = "Precatório"
    - Prioridade: HIGH (despachos), MEDIUM (cessão/art.100), LOW (alertas)
    - Tolerante a OCR e variações de acentuação
    - Contexto de 80 chars ao redor do match

    Uso:
        matcher = KeywordMatcher()

        # Todos os matches com filtro de exclusão
        results = matcher.match_all(texto)

        # Verificar se é relevante (tem trigger/RPV)
        if matcher.is_relevant(texto):
            ...

        # Resumo completo
        report = matcher.summary(texto)
    """

    def __init__(
        self,
        rules: Sequence[KeywordRule] | None = None,
        context_chars: int = 80,
    ):
        self._rules = tuple(rules) if rules is not None else KEYWORDS_CONFIG
        self._context_chars = context_chars

    # ── Filtro de exclusão ──────────────────────────────────

    @staticmethod
    def has_exclusion_signals(text: str) -> bool:
        """
        Verifica se o texto contém sinais de precatório JÁ FORMADO.
        Se True, o texto deve ser descartado ou marcado baixa prioridade.
        """
        if not text:
            return False
        for pat in EXCLUSION_PATTERNS:
            if pat.search(text):
                return True
        # Fallback normalizado
        text_norm = normalize_text(text)
        for pat in EXCLUSION_PATTERNS:
            if pat.search(text_norm):
                return True
        return False

    @staticmethod
    def has_positive_context(text: str) -> bool:
        """
        Verifica se o texto contém classes judiciais desejáveis
        (Cumprimento de Sentença, Execução contra Fazenda, etc.)
        """
        if not text:
            return False
        if _RE_POSITIVE_CONTEXT.search(text):
            return True
        text_norm = normalize_text(text)
        return bool(_RE_POSITIVE_CONTEXT.search(text_norm))

    # ── Métodos públicos ────────────────────────────────────

    def match(self, text: str) -> MatchResult:
        """Retorna o primeiro match encontrado no texto."""
        if not text:
            return NO_MATCH

        for rule in self._rules:
            m = rule.pattern.search(text)
            if m:
                return self._build_result(text, m, rule)

        text_norm = normalize_text(text)
        if text_norm != text.lower():
            for rule in self._rules:
                m = rule.pattern.search(text_norm)
                if m:
                    return self._build_result(text, m, rule, use_norm_pos=True)

        return NO_MATCH

    def match_all(self, text: str) -> list[MatchResult]:
        """
        Retorna todos os matches (sem duplicatas de label).
        NÃO aplica filtro de exclusão — isso é feito na camada de serviço.
        """
        if not text:
            return []

        results: list[MatchResult] = []
        seen_labels: set[str] = set()

        for rule in self._rules:
            if rule.label in seen_labels:
                continue
            m = rule.pattern.search(text)
            if m:
                results.append(self._build_result(text, m, rule))
                seen_labels.add(rule.label)

        text_norm = normalize_text(text)
        if text_norm != text.lower():
            for rule in self._rules:
                if rule.label in seen_labels:
                    continue
                m = rule.pattern.search(text_norm)
                if m:
                    results.append(
                        self._build_result(text, m, rule, use_norm_pos=True)
                    )
                    seen_labels.add(rule.label)

        return results

    def match_by_category(
        self, text: str, category: str
    ) -> list[MatchResult]:
        """Retorna matches apenas de uma categoria específica."""
        filtered = [r for r in self._rules if r.category == category.upper()]
        sub_matcher = KeywordMatcher(
            rules=filtered, context_chars=self._context_chars
        )
        return sub_matcher.match_all(text)

    def is_relevant(self, text: str) -> bool:
        """
        Verifica se o texto contém termos relevantes (TRIGGER, RPV, RENUNCIA,
        CESSAO, ART100) E não tem sinais de exclusão.
        """
        if not text:
            return False

        # Primeiro: verificar se tem match relevante
        has_match = False
        for rule in RELEVANCE_RULES:
            if rule.pattern.search(text):
                has_match = True
                break

        if not has_match:
            text_norm = normalize_text(text)
            if text_norm != text.lower():
                for rule in RELEVANCE_RULES:
                    if rule.pattern.search(text_norm):
                        has_match = True
                        break

        if not has_match:
            return False

        # Segundo: verificar filtro de exclusão
        # Se tiver sinais de exclusão E não tiver trigger HIGH, descarta
        if self.has_exclusion_signals(text):
            # Exceção: se tiver trigger HIGH (despacho de expedição), manter
            for rule in TRIGGER_RULES:
                if rule.pattern.search(text):
                    return True
            text_norm = normalize_text(text)
            for rule in TRIGGER_RULES:
                if rule.pattern.search(text_norm):
                    return True
            return False  # Tem exclusão mas não tem trigger → descarta

        return True

    def classify_type(self, text: str) -> str | None:
        """
        Classifica: "TRIGGER" (despacho), "RPV", "RENUNCIA",
        "CESSAO", "ART100", ou None.
        Prioridade: TRIGGER > RPV > RENUNCIA > CESSAO > ART100
        """
        if not text:
            return None

        text_norm = normalize_text(text)

        for rules, label in [
            (TRIGGER_RULES, "TRIGGER"),
            (RPV_RULES, "RPV"),
            (RENUNCIA_RULES, "RENÚNCIA"),
            (CESSAO_RULES, "CESSÃO"),
            (ART100_RULES, "ART. 100"),
        ]:
            for rule in rules:
                if rule.pattern.search(text) or rule.pattern.search(text_norm):
                    return label

        return None

    def classify_priority(self, text: str) -> str:
        """
        Determina prioridade do texto:
        - HIGH: Tem trigger phrase (despacho de expedição)
        - MEDIUM: Tem RPV/cessão/art.100 sem exclusão
        - LOW: Tem alertas ou sinais de exclusão
        - NONE: Nada relevante
        """
        if not text:
            return "NONE"

        matches = self.match_all(text)
        if not matches:
            return "NONE"

        # Verificar se tem trigger
        has_trigger = any(m.category == "TRIGGER" for m in matches)
        if has_trigger:
            return "HIGH"

        # Verificar se tem RPV/renúncia
        has_rpv = any(m.category in ("RPV", "RENUNCIA") for m in matches)
        if has_rpv and not self.has_exclusion_signals(text):
            return "HIGH"

        # Cessão ou art.100
        has_cessao = any(m.category in ("CESSAO", "ART100") for m in matches)
        if has_cessao and not self.has_exclusion_signals(text):
            return "MEDIUM"

        # Tem matches mas com exclusão → baixa
        if self.has_exclusion_signals(text):
            return "LOW"

        return "MEDIUM"

    def extract_alerts(self, text: str) -> list[str]:
        """Extrai labels de alertas detectados."""
        results = self.match_by_category(text, "ALERT")
        return [r.matched_term for r in results]

    def extract_financial(self, text: str) -> list[str]:
        """Extrai valores monetários (R$) do texto."""
        if not text:
            return []
        return _RE_VALOR_MONETARIO.findall(text)

    def summary(self, text: str) -> dict:
        """
        Resumo completo da análise com Shift Left.

        Returns:
            {
                "is_relevant": bool,
                "type": str | None,
                "priority": "HIGH" | "MEDIUM" | "LOW" | "NONE",
                "has_exclusion": bool,
                "has_positive_context": bool,
                "total_matches": int,
                "categories": {"TRIGGER": [...], "RPV": [...], ...},
                "alerts": [...],
                "financial_values": [...],
                "matches": [MatchResult.to_dict(), ...],
            }
        """
        all_matches = self.match_all(text)

        categories: dict[str, list[str]] = {}
        for m in all_matches:
            cat = m.category
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(m.matched_term)

        return {
            "is_relevant": self.is_relevant(text),
            "type": self.classify_type(text),
            "priority": self.classify_priority(text),
            "has_exclusion": self.has_exclusion_signals(text),
            "has_positive_context": self.has_positive_context(text),
            "total_matches": len(all_matches),
            "categories": categories,
            "alerts": self.extract_alerts(text),
            "financial_values": self.extract_financial(text),
            "matches": [m.to_dict() for m in all_matches],
        }

    # ── Helpers privados ────────────────────────────────────

    def _build_result(
        self,
        original_text: str,
        m: re.Match,
        rule: KeywordRule,
        use_norm_pos: bool = False,
    ) -> MatchResult:
        """Constrói MatchResult com context_snippet."""
        start = m.start()
        end = m.end()

        ctx_start = max(0, start - self._context_chars)
        ctx_end = min(len(original_text), end + self._context_chars)

        snippet = original_text[ctx_start:ctx_end].strip()

        if ctx_start > 0:
            snippet = "..." + snippet
        if ctx_end < len(original_text):
            snippet = snippet + "..."

        return MatchResult(
            has_match=True,
            matched_term=rule.label,
            context_snippet=snippet,
            category=rule.category,
            priority=rule.priority,
            start=start,
            end=end,
        )
