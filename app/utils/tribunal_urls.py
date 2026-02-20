"""
Mapeamento de tribunais → URLs de consulta processual.

A maioria dos tribunais brasileiros NÃO suporta deep-link direto por
número de processo (exigem formulário POST ou CAPTCHA).
Para esses casos, linkamos para a página de busca.

Tipos de link:
  - "direct": URL que abre o processo diretamente (só TRF4 confirmado)
  - "search": URL da página de busca (usuário cola o número)
"""

import re

# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────

def _numero_cnj_raw(numero: str) -> str:
    """Remove formatação do número CNJ, retornando 20 dígitos."""
    return re.sub(r"\D", "", numero)


# ──────────────────────────────────────────────────────────────────
# Mapeamento tribunal → URL de consulta processual
# ──────────────────────────────────────────────────────────────────

TRIBUNAL_URLS: dict[str, dict] = {
    # ── Tribunais Superiores ──
    "STF": {
        "url": "https://portal.stf.jus.br/processos/",
        "nome": "Supremo Tribunal Federal",
    },
    "STJ": {
        "url": "https://processo.stj.jus.br/processo/pesquisa/",
        "nome": "Superior Tribunal de Justiça",
    },
    "TST": {
        "url": "https://pje.tst.jus.br/consultaprocessual/",
        "nome": "Tribunal Superior do Trabalho",
    },
    "TSE": {
        "url": "https://www.tse.jus.br/servicos-judiciais/processos",
        "nome": "Tribunal Superior Eleitoral",
    },
    "STM": {
        "url": "https://www.stm.jus.br/servicos-stm/processos",
        "nome": "Superior Tribunal Militar",
    },

    # ── Tribunais Regionais Federais ──
    "TRF1": {
        "url": "https://processual.trf1.jus.br/consultaProcessual/numeroProcesso.php?secao=TRF1",
        "pje": "https://pje1g.trf1.jus.br/consultapublica/ConsultaPublica/listView.seam",
        "nome": "Tribunal Regional Federal da 1ª Região",
    },
    "TRF2": {
        "url": "https://eproc.trf2.jus.br/eproc/externo_controlador.php?acao=processo_consulta_publica",
        "nome": "Tribunal Regional Federal da 2ª Região",
    },
    "TRF3": {
        "url": "https://pje1g.trf3.jus.br/pje/ConsultaPublica/listView.seam",
        "nome": "Tribunal Regional Federal da 3ª Região",
    },
    "TRF4": {
        "url": "https://consulta.trf4.jus.br/trf4/controlador.php?acao=consulta_processual_pesquisa",
        "direct": True,  # Suporta link direto!
        "nome": "Tribunal Regional Federal da 4ª Região",
    },
    "TRF5": {
        "url": "https://pje.trf5.jus.br/pje/ConsultaPublica/listView.seam",
        "nome": "Tribunal Regional Federal da 5ª Região",
    },
    "TRF6": {
        "url": "https://pje1g.trf6.jus.br/consultapublica/ConsultaPublica/listView.seam",
        "nome": "Tribunal Regional Federal da 6ª Região",
    },

    # ── Tribunais de Justiça Estaduais ──
    "TJAC": {"url": "https://esaj.tjac.jus.br/cpopg/open.do", "nome": "TJ do Acre"},
    "TJAL": {"url": "https://www2.tjal.jus.br/cpopg/open.do", "nome": "TJ de Alagoas"},
    "TJAM": {"url": "https://consultasaj.tjam.jus.br/cpopg/open.do", "nome": "TJ do Amazonas"},
    "TJAP": {"url": "https://tucujuris.tjap.jus.br/tucujuris/publico/", "nome": "TJ do Amapá"},
    "TJBA": {"url": "https://esaj.tjba.jus.br/cpopg/open.do", "nome": "TJ da Bahia"},
    "TJCE": {"url": "https://esaj.tjce.jus.br/cpopg/open.do", "nome": "TJ do Ceará"},
    "TJDFT": {"url": "https://pje.tjdft.jus.br/consultapublica/ConsultaPublica/listView.seam", "nome": "TJ do Distrito Federal"},
    "TJES": {"url": "https://sistemas.tjes.jus.br/consulta/", "nome": "TJ do Espírito Santo"},
    "TJGO": {"url": "https://projudi.tjgo.jus.br/BuscaProcessoPublica", "nome": "TJ de Goiás"},
    "TJMA": {"url": "https://pje.tjma.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ do Maranhão"},
    "TJMG": {"url": "https://www5.tjmg.jus.br/processoTJ/", "nome": "TJ de Minas Gerais"},
    "TJMS": {"url": "https://esaj.tjms.jus.br/cpopg5/open.do", "nome": "TJ de Mato Grosso do Sul"},
    "TJMT": {"url": "https://pje.tjmt.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ de Mato Grosso"},
    "TJPA": {"url": "https://consultas.tjpa.jus.br/consultaprocessual/", "nome": "TJ do Pará"},
    "TJPB": {"url": "https://pje.tjpb.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ da Paraíba"},
    "TJPE": {"url": "https://pje.tjpe.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ de Pernambuco"},
    "TJPI": {"url": "https://pje.tjpi.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ do Piauí"},
    "TJPR": {"url": "https://projudi.tjpr.jus.br/projudi/", "nome": "TJ do Paraná"},
    "TJRJ": {"url": "https://www3.tjrj.jus.br/ejud/ConsultaProcesso.aspx", "nome": "TJ do Rio de Janeiro"},
    "TJRN": {"url": "https://pje1g.tjrn.jus.br/consultapublica/ConsultaPublica/listView.seam", "nome": "TJ do Rio Grande do Norte"},
    "TJRO": {"url": "https://pje.tjro.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ de Rondônia"},
    "TJRR": {"url": "https://pje.tjrr.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ de Roraima"},
    "TJRS": {"url": "https://www.tjrs.jus.br/novo/busca/?return=proc", "nome": "TJ do Rio Grande do Sul"},
    "TJSC": {"url": "https://esaj.tjsc.jus.br/cpopg/open.do", "nome": "TJ de Santa Catarina"},
    "TJSE": {"url": "https://pje.tjse.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ de Sergipe"},
    "TJSP": {"url": "https://esaj.tjsp.jus.br/cpopg/open.do", "nome": "TJ de São Paulo"},
    "TJTO": {"url": "https://pje.tjto.jus.br/pje/ConsultaPublica/listView.seam", "nome": "TJ do Tocantins"},

    # ── Tribunais Regionais do Trabalho ──
    "TRT1":  {"url": "https://pje.trt1.jus.br/consultaprocessual/", "nome": "TRT da 1ª Região (RJ)"},
    "TRT2":  {"url": "https://pje.trt2.jus.br/consultaprocessual/", "nome": "TRT da 2ª Região (SP)"},
    "TRT3":  {"url": "https://pje.trt3.jus.br/consultaprocessual/", "nome": "TRT da 3ª Região (MG)"},
    "TRT4":  {"url": "https://pje.trt4.jus.br/consultaprocessual/", "nome": "TRT da 4ª Região (RS)"},
    "TRT5":  {"url": "https://pje.trt5.jus.br/consultaprocessual/", "nome": "TRT da 5ª Região (BA)"},
    "TRT6":  {"url": "https://pje.trt6.jus.br/consultaprocessual/", "nome": "TRT da 6ª Região (PE)"},
    "TRT7":  {"url": "https://pje.trt7.jus.br/consultaprocessual/", "nome": "TRT da 7ª Região (CE)"},
    "TRT8":  {"url": "https://pje.trt8.jus.br/consultaprocessual/", "nome": "TRT da 8ª Região (PA/AP)"},
    "TRT9":  {"url": "https://pje.trt9.jus.br/consultaprocessual/", "nome": "TRT da 9ª Região (PR)"},
    "TRT10": {"url": "https://pje.trt10.jus.br/consultaprocessual/", "nome": "TRT da 10ª Região (DF/TO)"},
    "TRT11": {"url": "https://pje.trt11.jus.br/consultaprocessual/", "nome": "TRT da 11ª Região (AM/RR)"},
    "TRT12": {"url": "https://pje.trt12.jus.br/consultaprocessual/", "nome": "TRT da 12ª Região (SC)"},
    "TRT13": {"url": "https://pje.trt13.jus.br/consultaprocessual/", "nome": "TRT da 13ª Região (PB)"},
    "TRT14": {"url": "https://pje.trt14.jus.br/consultaprocessual/", "nome": "TRT da 14ª Região (RO/AC)"},
    "TRT15": {"url": "https://pje.trt15.jus.br/consultaprocessual/", "nome": "TRT da 15ª Região (Campinas)"},
    "TRT16": {"url": "https://pje.trt16.jus.br/consultaprocessual/", "nome": "TRT da 16ª Região (MA)"},
    "TRT17": {"url": "https://pje.trt17.jus.br/consultaprocessual/", "nome": "TRT da 17ª Região (ES)"},
    "TRT18": {"url": "https://pje.trt18.jus.br/consultaprocessual/", "nome": "TRT da 18ª Região (GO)"},
    "TRT19": {"url": "https://pje.trt19.jus.br/consultaprocessual/", "nome": "TRT da 19ª Região (AL)"},
    "TRT20": {"url": "https://pje.trt20.jus.br/consultaprocessual/", "nome": "TRT da 20ª Região (SE)"},
    "TRT21": {"url": "https://pje.trt21.jus.br/consultaprocessual/", "nome": "TRT da 21ª Região (RN)"},
    "TRT22": {"url": "https://pje.trt22.jus.br/consultaprocessual/", "nome": "TRT da 22ª Região (PI)"},
    "TRT23": {"url": "https://pje.trt23.jus.br/consultaprocessual/", "nome": "TRT da 23ª Região (MT)"},
    "TRT24": {"url": "https://pje.trt24.jus.br/consultaprocessual/", "nome": "TRT da 24ª Região (MS)"},
}


def gerar_url_consulta(numero_processo: str, tribunal: str) -> dict:
    """
    Gera a melhor URL de consulta para o processo no portal do tribunal.

    Args:
        numero_processo: Número do processo (formatado ou 20 dígitos)
        tribunal: Sigla do tribunal (ex: TRF1, TJSP, STJ)

    Returns:
        {
            "url": str,                  # URL para abrir
            "tipo": "direct" | "search", # direct = abre o processo, search = página de busca
            "tribunal_nome": str,        # Nome completo do tribunal
        }
    """
    tribunal_upper = tribunal.upper().strip()
    config = TRIBUNAL_URLS.get(tribunal_upper)

    if not config:
        # Fallback genérico
        return {
            "url": "https://www.cnj.jus.br/pjecnj/ConsultaPublica/listView.seam",
            "tipo": "search",
            "tribunal_nome": tribunal_upper,
        }

    # TRF4: único que suporta link direto confirmado
    if config.get("direct"):
        raw = _numero_cnj_raw(numero_processo)
        url = (
            f"https://consulta.trf4.jus.br/trf4/controlador.php"
            f"?acao=consulta_processual_valida_pesquisa"
            f"&selForma=NU&txtValor={raw}"
        )
        return {
            "url": url,
            "tipo": "direct",
            "tribunal_nome": config.get("nome", tribunal_upper),
        }

    return {
        "url": config["url"],
        "tipo": "search",
        "tribunal_nome": config.get("nome", tribunal_upper),
    }
