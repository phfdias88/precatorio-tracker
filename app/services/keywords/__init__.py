"""
Keyword matching engine para publicacoes juridicas brasileiras.

Modulo responsavel por identificar termos de precatorio/RPV em textos
extraidos de Diarios de Justica, tolerando variacoes de OCR,
acentuacao e abreviacoes comuns do judiciario.
"""

from app.services.keywords.matcher import KeywordMatcher, normalize_text

__all__ = ["KeywordMatcher", "normalize_text"]
