import { useState, useCallback, useRef, useEffect } from "react";
import {
  Upload,
  FileText,
  AlertTriangle,
  Scale,
  RefreshCw,
  CheckCircle2,
  XCircle,
  ChevronDown,
  Download,
  Calendar,
  BookOpen,
  Clock,
  Search,
  FileBarChart,
  Newspaper,
  Gavel,
  Info,
  ExternalLink,
  BarChart3,
  CalendarRange,
  Tag,
  Trash2,
  User,
  Briefcase,
  Building2,
  Hash,
  Link,
  FileSearch,
} from "lucide-react";
import Card from "../components/ui/Card";
import Button from "../components/ui/Button";
import Badge from "../components/ui/Badge";
import Spinner from "../components/ui/Spinner";
import Modal from "../components/ui/Modal";
import CrawlerSearch from "../components/CrawlerSearch";
import PrecatorioForm from "../components/PrecatorioForm";
import * as precApi from "../api/precatorios";
import {
  uploadPdf,
  processarTexto,
  buscarDiario,
  buscarDJEN,
  listarDownloads,
  limparDownloads,
  relatorioDiario,
} from "../api/diario";

const CADERNOS = [
  { codigo: "DJEN", nome: "DJEN — Judicial TJRJ (Inteiro Teor)", ativo: true, djen: true },
  { codigo: "A", nome: "Administrativo (DJRJ)", ativo: true },
  { codigo: "E", nome: "Editais e Leiloes (DJRJ)", ativo: true },
  { codigo: "S", nome: "Judicial 2a Instancia (descontinuado)", ativo: false },
  { codigo: "C", nome: "Judicial 1a Instancia Capital (descontinuado)", ativo: false },
  { codigo: "I", nome: "Judicial 1a Instancia Interior (descontinuado)", ativo: false },
];

function formatDateBR(isoDate) {
  if (!isoDate) return "";
  const [y, m, d] = isoDate.split("-");
  return `${d}/${m}/${y}`;
}

function todayISO() {
  return new Date().toISOString().split("T")[0];
}

/**
 * Constroi a URL do TJRJ para abrir o PDF do diario numa pagina especifica.
 */
function buildDjrjUrl(dataBR, pagina, arquivoOrigem) {
  if (!dataBR) return null;
  let cadernoCode = "A";
  if (arquivoOrigem) {
    const match = arquivoOrigem.match(/djrj_[\d-]+_([A-Z])_/i);
    if (match) cadernoCode = match[1].toUpperCase();
  }
  const pag = pagina != null ? pagina : -1;
  return `https://www3.tjrj.jus.br/consultadje/pdf.aspx?dtPub=${encodeURIComponent(dataBR)}&caderno=${cadernoCode}&pagina=${pag}`;
}

// Cores por categoria de keyword match (Shift Left)
const CATEGORY_COLORS = {
  TRIGGER: "bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-200",
  RPV: "bg-purple-100 dark:bg-purple-900/40 text-purple-800 dark:text-purple-200",
  RENUNCIA: "bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-200",
  CESSAO: "bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-200",
  ART100: "bg-indigo-100 dark:bg-indigo-900/40 text-indigo-800 dark:text-indigo-200",
  ALERT: "bg-orange-100 dark:bg-orange-900/40 text-orange-700 dark:text-orange-300",
  FINANCIAL: "bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300",
};

const CATEGORY_LABELS = {
  TRIGGER: "Despacho",
  RPV: "RPV/OPV",
  RENUNCIA: "Renúncia",
  CESSAO: "Cessão",
  ART100: "Art. 100",
  ALERT: "Alerta",
  FINANCIAL: "Valor",
};

const PRIORITY_COLORS = {
  HIGH: "bg-red-500 text-white",
  MEDIUM: "bg-yellow-500 text-white",
  LOW: "bg-gray-400 text-white",
};

const PRIORITY_LABELS = {
  HIGH: "ALTA",
  MEDIUM: "MÉDIA",
  LOW: "BAIXA",
};

// Categorias relevantes (Shift Left)
const RELEVANT_CATS = new Set(["TRIGGER", "RPV", "RENUNCIA", "CESSAO", "ART100"]);

export default function CrawlerPage() {
  // ── 2 tabs: diario | processo ──
  const [tab, setTab] = useState("diario");

  // ── Sub-view dentro da aba Diario ──
  const [subView, setSubView] = useState("buscar"); // buscar | relatorio

  // ── Buscar Diario state ──
  const [dataBusca, setDataBusca] = useState(todayISO());
  const [caderno, setCaderno] = useState("DJEN");
  const [forcar, setForcar] = useState(false);
  const [buscando, setBuscando] = useState(false);
  const [etapaBusca, setEtapaBusca] = useState("");
  const [downloads, setDownloads] = useState([]);
  const [downloadsTotal, setDownloadsTotal] = useState(0);

  // ── Upload / Texto (opcoes alternativas, colapsadas) ──
  const [showAltInput, setShowAltInput] = useState(false);
  const [altMode, setAltMode] = useState("upload"); // upload | texto
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef(null);
  const [texto, setTexto] = useState("");
  const [nomeArquivo, setNomeArquivo] = useState("");
  const [processando, setProcessando] = useState(false);

  // ── Resultado / Error ──
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState(null);
  const [showResult, setShowResult] = useState(false);

  // ── Busca em lote state ──
  const [batchMode, setBatchMode] = useState(false);
  const [batchDataFim, setBatchDataFim] = useState("");
  const [batchProgress, setBatchProgress] = useState(null);
  const [batchResultados, setBatchResultados] = useState([]);

  // ── Crawler DataJud state ──
  const [importData, setImportData] = useState(null);
  const [saving, setSaving] = useState(false);

  // ── Relatorio state ──
  const [relatorio, setRelatorio] = useState(null);
  const [loadingRelatorio, setLoadingRelatorio] = useState(false);
  const [dataRelatorio, setDataRelatorio] = useState(todayISO());

  // Load downloads on mount
  useEffect(() => {
    fetchDownloads();
  }, []);

  // ── Handlers ──

  const handleBuscarDiario = useCallback(async () => {
    if (!dataBusca) {
      setError("Selecione uma data.");
      return;
    }
    const dataBR = formatDateBR(dataBusca);
    setBuscando(true);
    setError(null);
    setResultado(null);

    // DJEN usa endpoint separado
    if (caderno === "DJEN") {
      setEtapaBusca("Consultando DJEN/DataJud (TJRJ)...");
      try {
        const res = await buscarDJEN(dataBR, forcar);
        setResultado({ caderno: "DJEN", nome: "DJEN — Judicial TJRJ", ...res });
      } catch (err) {
        setError(err.response?.data?.detail || "Erro ao buscar DJEN.");
        setResultado(null);
      }
      setShowResult(true);
      setEtapaBusca("");
      fetchDownloads();
      setDataRelatorio(dataBusca);
      fetchRelatorio(dataBusca);
      setBuscando(false);
      return;
    }

    // Se "TODOS", busca cada caderno ativo em sequencia (exceto DJEN)
    const cadernosParaBuscar =
      caderno === "TODOS"
        ? CADERNOS.filter((c) => c.ativo && !c.djen).map((c) => c.codigo)
        : [caderno];

    const resultados = [];
    let ultimoErro = null;

    for (const cad of cadernosParaBuscar) {
      const cadernoNome = CADERNOS.find((c) => c.codigo === cad)?.nome || cad;
      setEtapaBusca(
        cadernosParaBuscar.length > 1
          ? `Caderno ${cad} (${cadernoNome})...`
          : "Baixando PDF do DJRJ..."
      );
      try {
        const res = await buscarDiario(dataBR, cad, forcar);
        resultados.push({ caderno: cad, nome: cadernoNome, ...res });
      } catch (err) {
        ultimoErro = err;
        resultados.push({
          caderno: cad,
          nome: cadernoNome,
          status: "erro",
          total_paginas: 0,
          paginas_com_match: 0,
          total_matches: 0,
          paginas: [],
          mensagem: err.response?.data?.detail || `Erro ao buscar caderno ${cad}.`,
        });
      }
    }

    // Consolida resultados se buscou multiplos cadernos
    if (cadernosParaBuscar.length > 1) {
      const consolidado = {
        total_paginas: resultados.reduce((s, r) => s + (r.total_paginas || 0), 0),
        paginas_com_match: resultados.reduce((s, r) => s + (r.paginas_com_match || 0), 0),
        total_matches: resultados.reduce((s, r) => s + (r.total_matches || 0), 0),
        paginas: resultados.flatMap((r) => r.paginas || []),
        resultados_por_caderno: resultados,
        mensagem: resultados
          .map(
            (r) =>
              `${r.caderno} (${r.nome}): ${r.total_matches || 0} matches, ${r.paginas_com_match || 0} pag.${r.status === "erro" ? " — ERRO" : ""}`
          )
          .join("\n"),
      };
      setResultado(consolidado);
    } else {
      setResultado(resultados[0]);
    }

    setShowResult(true);
    setEtapaBusca("");
    fetchDownloads();
    setDataRelatorio(dataBusca);
    fetchRelatorio(dataBusca);

    if (resultados.every((r) => r.status === "erro") && ultimoErro) {
      setError(ultimoErro.response?.data?.detail || "Erro ao buscar diario.");
    }

    setBuscando(false);
  }, [dataBusca, caderno, forcar]);

  const handleUpload = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Apenas arquivos PDF sao aceitos.");
      return;
    }
    setUploading(true);
    setError(null);
    setResultado(null);
    try {
      const res = await uploadPdf(file);
      setResultado(res);
      setShowResult(true);
    } catch (err) {
      setError(err.response?.data?.detail || "Erro ao processar PDF.");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }, []);

  const handleProcessarTexto = useCallback(async () => {
    if (texto.trim().length < 50) {
      setError("O texto deve ter pelo menos 50 caracteres.");
      return;
    }
    setProcessando(true);
    setError(null);
    setResultado(null);
    try {
      const res = await processarTexto(texto, nomeArquivo || "texto_manual");
      setResultado(res);
      setShowResult(true);
      setTexto("");
      setNomeArquivo("");
    } catch (err) {
      setError(err.response?.data?.detail || "Erro ao processar texto.");
    } finally {
      setProcessando(false);
    }
  }, [texto, nomeArquivo]);

  const fetchDownloads = useCallback(async () => {
    try {
      const res = await listarDownloads(0, 50);
      setDownloads(res.items);
      setDownloadsTotal(res.total);
    } catch {
      // silent
    }
  }, []);

  const handleLimparHistorico = useCallback(async () => {
    if (!window.confirm("Tem certeza que deseja apagar todo o histórico de buscas?")) return;
    try {
      await limparDownloads();
      setDownloads([]);
      setDownloadsTotal(0);
      setRelatorio(null);
    } catch {
      setError("Erro ao limpar histórico.");
    }
  }, []);

  const fetchRelatorio = useCallback(async (data) => {
    if (!data) return;
    setLoadingRelatorio(true);
    try {
      const res = await relatorioDiario(data);
      setRelatorio(res);
    } catch {
      setRelatorio(null);
    } finally {
      setLoadingRelatorio(false);
    }
  }, []);

  const handleBuscarLote = useCallback(async () => {
    if (!dataBusca || !batchDataFim) return;

    const start = new Date(dataBusca + "T12:00:00");
    const end = new Date(batchDataFim + "T12:00:00");
    if (end < start) {
      setError("Data fim deve ser posterior a data inicio.");
      return;
    }

    const diasUteis = [];
    const cursor = new Date(start);
    while (cursor <= end && diasUteis.length < 30) {
      const dow = cursor.getDay();
      if (dow !== 0 && dow !== 6) {
        diasUteis.push(new Date(cursor));
      }
      cursor.setDate(cursor.getDate() + 1);
    }

    if (diasUteis.length === 0) {
      setError("Nenhum dia util no periodo selecionado.");
      return;
    }

    setBuscando(true);
    setError(null);
    setBatchResultados([]);

    const isDJEN = caderno === "DJEN";
    const cadernosParaBuscar = isDJEN
      ? ["DJEN"]
      : caderno === "TODOS"
        ? CADERNOS.filter((c) => c.ativo && !c.djen).map((c) => c.codigo)
        : [caderno];

    const resultados = [];

    for (let i = 0; i < diasUteis.length; i++) {
      const d = diasUteis[i];
      const dataBR = `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`;
      setBatchProgress({ current: i + 1, total: diasUteis.length, data: dataBR });

      let matchesTotal = 0;
      let erroMsg = null;

      if (isDJEN) {
        try {
          const res = await buscarDJEN(dataBR, forcar);
          matchesTotal += res.total_matches || 0;
        } catch (err) {
          erroMsg = err.response?.data?.detail || "Erro DJEN";
        }
      } else {
        for (const cad of cadernosParaBuscar) {
          try {
            const res = await buscarDiario(dataBR, cad, forcar);
            matchesTotal += res.total_matches || 0;
          } catch (err) {
            erroMsg = err.response?.data?.detail || `Erro caderno ${cad}`;
          }
        }
      }

      resultados.push({
        data: dataBR,
        matches: matchesTotal,
        status: erroMsg && matchesTotal === 0 ? "erro" : "ok",
        mensagem: erroMsg,
      });
    }

    setBatchResultados(resultados);
    setBatchProgress(null);
    setBuscando(false);
    fetchDownloads();
  }, [dataBusca, batchDataFim, caderno, forcar]);

  function handleImport(crawlerResult) {
    setImportData({
      numero_processo: crawlerResult.numero_processo,
      cpf_cnpj: crawlerResult.cpf_cnpj,
      beneficiario: crawlerResult.beneficiario,
      valor: crawlerResult.valor,
      tribunal: crawlerResult.tribunal,
      vara: crawlerResult.vara,
      data_publicacao: crawlerResult.data_publicacao,
      observacoes: "",
    });
  }

  async function handleSubmitImport(payload) {
    setSaving(true);
    try {
      await precApi.create(payload);
      setImportData(null);
      alert("Precatorio importado com sucesso!");
    } catch (err) {
      alert(err.response?.data?.detail || "Erro ao importar");
    } finally {
      setSaving(false);
    }
  }

  const handleTabChange = (newTab) => {
    setTab(newTab);
    setError(null);
    if (newTab === "diario") fetchDownloads();
  };

  return (
    <div className="space-y-5">
      {/* ═══ Tabs principais (2 tabs: Diario + DataJud) ═══ */}
      <div className="flex gap-1 bg-gray-100 dark:bg-gray-800 p-1 rounded-lg w-fit">
        <TabButton
          active={tab === "diario"}
          onClick={() => handleTabChange("diario")}
          icon={Newspaper}
          label="Diario DJRJ"
        />
        <TabButton
          active={tab === "processo"}
          onClick={() => handleTabChange("processo")}
          icon={Gavel}
          label="DataJud"
        />
      </div>

      {/* Error banner */}
      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-400 text-sm">
          <XCircle size={16} className="shrink-0" />
          <span className="flex-1">{error}</span>
          <button
            onClick={() => setError(null)}
            className="ml-auto text-red-400 hover:text-red-600 text-lg leading-none"
          >
            &times;
          </button>
        </div>
      )}

      {/* ╔══════════════════════════════════════════════╗
           ║           TAB: DIARIO DJRJ                   ║
           ╚══════════════════════════════════════════════╝ */}
      {tab === "diario" && (
        <div className="space-y-4">
          {/* Sub-nav: Buscar | Relatorio */}
          <div className="flex gap-2 border-b border-gray-200 dark:border-gray-700">
            <SubTabButton
              active={subView === "buscar"}
              onClick={() => setSubView("buscar")}
              icon={Download}
              label="Buscar Diario"
            />
            <SubTabButton
              active={subView === "relatorio"}
              onClick={() => {
                setSubView("relatorio");
                fetchRelatorio(dataRelatorio);
              }}
              icon={FileBarChart}
              label="Relatorio do Dia"
            />
          </div>

          {/* ── SUB: Buscar Diario ── */}
          {subView === "buscar" && (
            <div className="space-y-4">
              {/* Form principal */}
              <Card className="p-5">
                <div className="space-y-4">
                  <div className="flex items-start gap-3">
                    <div className="w-10 h-10 rounded-lg bg-primary-100 dark:bg-primary-900/30 flex items-center justify-center shrink-0">
                      <Download size={20} className="text-primary-600 dark:text-primary-400" />
                    </div>
                    <div>
                      <h3 className="font-semibold text-gray-900 dark:text-gray-100">
                        Buscar Diario de Justica (DJRJ)
                      </h3>
                      <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5">
                        Baixa o PDF do TJRJ e busca palavras-chave de precatorios/RPVs automaticamente.
                      </p>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
                        Data do Diario
                      </label>
                      <input
                        type="date"
                        value={dataBusca}
                        onChange={(e) => setDataBusca(e.target.value)}
                        max={todayISO()}
                        className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-gray-600 dark:text-gray-400 mb-1">
                        Caderno
                      </label>
                      <select
                        value={caderno}
                        onChange={(e) => setCaderno(e.target.value)}
                        className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                      >
                        {CADERNOS.map((c) => (
                          <option key={c.codigo} value={c.codigo} disabled={!c.ativo}>
                            {c.codigo} — {c.nome}
                          </option>
                        ))}
                        <option value="TODOS">--- DJRJ: Todos ativos (A + E) ---</option>
                      </select>
                    </div>
                    <div className="flex items-end">
                      <Button
                        onClick={handleBuscarDiario}
                        disabled={buscando || !dataBusca}
                        className="w-full"
                      >
                        {buscando ? (
                          <>
                            <Spinner size={16} />
                            <span className="truncate">{etapaBusca || "Processando..."}</span>
                          </>
                        ) : (
                          <>
                            {caderno === "DJEN" ? <Search size={16} /> : <Download size={16} />}
                            {caderno === "DJEN" ? "Consultar DJEN" : "Buscar"}
                          </>
                        )}
                      </Button>
                    </div>
                  </div>

                  {/* Opcoes inline */}
                  <div className="flex flex-wrap items-center gap-4 pt-1">
                    <label className="flex items-center gap-2 text-xs text-gray-500 dark:text-gray-400 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={forcar}
                        onChange={(e) => setForcar(e.target.checked)}
                        className="rounded border-gray-300 text-primary-600 focus:ring-primary-500 w-3.5 h-3.5"
                      />
                      <RefreshCw size={12} />
                      Reprocessar
                    </label>

                    <label className="flex items-center gap-2 text-xs text-gray-500 dark:text-gray-400 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={batchMode}
                        onChange={(e) => {
                          setBatchMode(e.target.checked);
                          if (!e.target.checked) {
                            setBatchProgress(null);
                            setBatchResultados([]);
                          }
                        }}
                        className="rounded border-gray-300 text-primary-600 focus:ring-primary-500 w-3.5 h-3.5"
                      />
                      <CalendarRange size={12} />
                      Buscar periodo (varias datas)
                    </label>

                    <button
                      onClick={() => setShowAltInput(!showAltInput)}
                      className="flex items-center gap-1.5 text-xs text-gray-500 dark:text-gray-400 hover:text-primary-600 dark:hover:text-primary-400 transition-colors"
                    >
                      <ChevronDown
                        size={12}
                        className={`transition-transform ${showAltInput ? "rotate-180" : ""}`}
                      />
                      Opcoes alternativas (Upload PDF / Colar Texto)
                    </button>
                  </div>

                  {/* Batch mode: data fim + botao */}
                  {batchMode && (
                    <div className="flex flex-wrap items-center gap-3 p-3 bg-blue-50 dark:bg-blue-900/15 border border-blue-100 dark:border-blue-800/50 rounded-lg">
                      <CalendarRange size={14} className="text-blue-500 shrink-0" />
                      <span className="text-xs text-blue-600 dark:text-blue-400 font-medium">
                        De {dataBusca ? formatDateBR(dataBusca) : "..."} ate:
                      </span>
                      <input
                        type="date"
                        value={batchDataFim}
                        onChange={(e) => setBatchDataFim(e.target.value)}
                        max={todayISO()}
                        className="px-2 py-1.5 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500"
                      />
                      <Button
                        size="sm"
                        onClick={handleBuscarLote}
                        disabled={buscando || !dataBusca || !batchDataFim}
                      >
                        {buscando ? (
                          <>
                            <Spinner size={14} />
                            {batchProgress
                              ? `${batchProgress.current}/${batchProgress.total}`
                              : "..."}
                          </>
                        ) : (
                          <>
                            <BarChart3 size={14} />
                            Buscar Periodo
                          </>
                        )}
                      </Button>
                      <span className="text-xs text-blue-500 dark:text-blue-400">
                        (max 30 dias uteis)
                      </span>
                    </div>
                  )}

                  {/* Batch progress */}
                  {batchProgress && (
                    <div className="p-3 bg-gray-50 dark:bg-gray-700/30 rounded-lg">
                      <div className="flex items-center gap-2 mb-2">
                        <Spinner size={14} />
                        <span className="text-sm font-medium text-gray-700 dark:text-gray-300">
                          Processando {batchProgress.data} ({batchProgress.current}/{batchProgress.total})...
                        </span>
                      </div>
                      <div className="w-full bg-gray-200 dark:bg-gray-600 rounded-full h-1.5">
                        <div
                          className="bg-primary-500 h-1.5 rounded-full transition-all"
                          style={{ width: `${(batchProgress.current / batchProgress.total) * 100}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Batch resultados */}
                  {batchResultados.length > 0 && !batchProgress && (
                    <div className="space-y-1.5 max-h-48 overflow-y-auto">
                      <p className="text-xs font-medium text-gray-500 dark:text-gray-400">
                        Resultado da busca em lote:
                      </p>
                      {batchResultados.map((br, i) => (
                        <div
                          key={i}
                          className={`flex items-center gap-2 p-2 rounded-lg text-xs ${
                            br.status === "erro"
                              ? "bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400"
                              : br.matches > 0
                                ? "bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400"
                                : "bg-gray-50 dark:bg-gray-700/30 text-gray-600 dark:text-gray-400"
                          }`}
                        >
                          <span className="font-medium">{br.data}</span>
                          {br.status === "erro" ? (
                            <span className="truncate">{br.mensagem}</span>
                          ) : (
                            <span>{br.matches} matches encontrados</span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Info dica */}
                  <div className="flex items-start gap-2 px-3 py-2 bg-blue-50 dark:bg-blue-900/15 border border-blue-100 dark:border-blue-800/50 rounded-lg">
                    <Info size={14} className="text-blue-500 mt-0.5 shrink-0" />
                    <p className="text-xs text-blue-600 dark:text-blue-400">
                      Desde 13/11/2024, cadernos judiciais (S, C, I) migraram para o DJEN.
                      Apenas <strong>A</strong> (Administrativo) e <strong>E</strong> (Editais) seguem
                      no DJERJ. Selecione apenas dias uteis.
                    </p>
                  </div>
                </div>
              </Card>

              {/* ── Opcoes alternativas (colapsavel) ── */}
              {showAltInput && (
                <Card className="p-4 border-dashed">
                  <div className="space-y-3">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-gray-500 dark:text-gray-400">
                        Metodo alternativo:
                      </span>
                      <div className="flex gap-1 bg-gray-100 dark:bg-gray-800 p-0.5 rounded-md">
                        <button
                          onClick={() => setAltMode("upload")}
                          className={`px-3 py-1 text-xs rounded-md transition-colors ${
                            altMode === "upload"
                              ? "bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 shadow-sm font-medium"
                              : "text-gray-500 dark:text-gray-400"
                          }`}
                        >
                          <Upload size={12} className="inline mr-1" />
                          Upload PDF
                        </button>
                        <button
                          onClick={() => setAltMode("texto")}
                          className={`px-3 py-1 text-xs rounded-md transition-colors ${
                            altMode === "texto"
                              ? "bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 shadow-sm font-medium"
                              : "text-gray-500 dark:text-gray-400"
                          }`}
                        >
                          <FileText size={12} className="inline mr-1" />
                          Colar Texto
                        </button>
                      </div>
                    </div>

                    {altMode === "upload" && (
                      <div
                        className={`relative border-2 border-dashed rounded-xl p-6 text-center transition-colors ${
                          uploading
                            ? "border-primary-300 bg-primary-50/50 dark:border-primary-700 dark:bg-primary-900/10"
                            : "border-gray-300 dark:border-gray-600 hover:border-primary-400 dark:hover:border-primary-600"
                        }`}
                      >
                        {uploading ? (
                          <div className="space-y-2">
                            <Spinner size={24} className="mx-auto" />
                            <p className="text-xs text-gray-500">Processando PDF...</p>
                          </div>
                        ) : (
                          <div className="space-y-2">
                            <Upload size={28} className="mx-auto text-gray-400" />
                            <label className="cursor-pointer">
                              <span className="text-sm text-primary-600 dark:text-primary-400 font-medium hover:underline">
                                Selecione um arquivo PDF
                              </span>
                              <input
                                ref={fileRef}
                                type="file"
                                accept=".pdf"
                                onChange={handleUpload}
                                className="hidden"
                              />
                            </label>
                            <p className="text-xs text-gray-400">PDF ate 100 MB</p>
                          </div>
                        )}
                      </div>
                    )}

                    {altMode === "texto" && (
                      <div className="space-y-3">
                        <input
                          type="text"
                          value={nomeArquivo}
                          onChange={(e) => setNomeArquivo(e.target.value)}
                          placeholder="Nome de referencia (opcional)"
                          className="w-full px-3 py-1.5 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                        />
                        <textarea
                          value={texto}
                          onChange={(e) => setTexto(e.target.value)}
                          rows={8}
                          placeholder="Cole aqui o texto do Diario de Justica..."
                          className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500 font-mono"
                        />
                        <div className="flex items-center justify-between">
                          <span className="text-xs text-gray-400">
                            {texto.length} caracteres (minimo 50)
                          </span>
                          <Button
                            size="sm"
                            onClick={handleProcessarTexto}
                            disabled={processando || texto.trim().length < 50}
                          >
                            {processando ? (
                              <>
                                <Spinner size={14} />
                                Processando...
                              </>
                            ) : (
                              <>
                                <FileText size={14} />
                                Processar
                              </>
                            )}
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                </Card>
              )}

              {/* Downloads recentes */}
              {downloads.length > 0 && (
                <Card className="p-4">
                  <div className="flex items-center gap-2 mb-3">
                    <Clock size={14} className="text-gray-400" />
                    <h3 className="text-sm font-medium text-gray-700 dark:text-gray-300">
                      Historico de Downloads
                    </h3>
                    <span className="text-xs text-gray-400 ml-auto">
                      {downloadsTotal} registro(s)
                    </span>
                    <button
                      onClick={handleLimparHistorico}
                      title="Limpar histórico"
                      className="p-1 rounded hover:bg-red-100 dark:hover:bg-red-900/30 text-gray-400 hover:text-red-500 transition-colors"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                  <div className="space-y-1.5 max-h-60 overflow-y-auto">
                    {downloads.map((dl) => (
                      <DownloadRow key={dl.id} dl={dl} />
                    ))}
                  </div>
                </Card>
              )}
            </div>
          )}

          {/* ── SUB: Relatorio do Dia ── */}
          {subView === "relatorio" && (
            <div className="space-y-4">
              <Card className="p-4">
                <div className="flex flex-wrap items-center gap-3">
                  <Calendar size={16} className="text-gray-400" />
                  <input
                    type="date"
                    value={dataRelatorio}
                    onChange={(e) => setDataRelatorio(e.target.value)}
                    max={todayISO()}
                    className="px-3 py-1.5 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
                  />
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => fetchRelatorio(dataRelatorio)}
                    disabled={loadingRelatorio}
                  >
                    {loadingRelatorio ? <Spinner size={14} /> : <Search size={14} />}
                    Carregar
                  </Button>
                  {relatorio && relatorio.total_paginas > 0 && (
                    <span className="text-xs text-red-600 dark:text-red-400 font-medium ml-auto">
                      {relatorio.total_paginas} despacho(s) de expedição
                    </span>
                  )}
                </div>
              </Card>

              {loadingRelatorio && (
                <div className="text-center py-12 text-gray-500 dark:text-gray-400">
                  <Spinner size={24} className="mx-auto mb-2" />
                  Carregando relatorio...
                </div>
              )}

              {!loadingRelatorio && relatorio && relatorio.total === 0 && (
                <Card className="p-8 text-center">
                  <Scale size={40} className="mx-auto mb-3 text-gray-300 dark:text-gray-600" />
                  <p className="text-gray-500 dark:text-gray-400">
                    Nenhum despacho de expedição encontrado em {formatDateBR(dataRelatorio)}.
                  </p>
                  <p className="text-sm text-gray-400 dark:text-gray-500 mt-1">
                    Busque o diário desta data primeiro na aba "Buscar Diário".
                  </p>
                </Card>
              )}

              {!loadingRelatorio && relatorio && relatorio.total > 0 && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between px-1">
                    <h2 className="text-base font-bold text-gray-900 dark:text-gray-100">
                      📋 {relatorio.titulo || relatorio.data_br}
                    </h2>
                    <span className="text-sm text-gray-500 dark:text-gray-400">
                      {relatorio.total_paginas} despacho(s) encontrado(s)
                    </span>
                  </div>
                  {relatorio.paginas.map((pg, idx) => (
                    <RelatorioPageSection key={idx} page={pg} dataBR={relatorio.data_br} />
                  ))}
                </div>
              )}

              {!loadingRelatorio && !relatorio && (
                <Card className="p-8 text-center">
                  <FileBarChart size={40} className="mx-auto mb-3 text-gray-300 dark:text-gray-600" />
                  <p className="text-gray-500 dark:text-gray-400">
                    Selecione uma data e clique em "Carregar" para ver o relatorio.
                  </p>
                </Card>
              )}
            </div>
          )}
        </div>
      )}

      {/* ╔══════════════════════════════════════════════╗
           ║           TAB: DATAJUD (PROCESSO)             ║
           ╚══════════════════════════════════════════════╝ */}
      {tab === "processo" && (
        <div className="space-y-4">
          <Card className="p-4">
            <div className="flex items-start gap-3">
              <div className="w-10 h-10 rounded-lg bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center shrink-0">
                <Gavel size={20} className="text-amber-600 dark:text-amber-400" />
              </div>
              <div>
                <h3 className="font-semibold text-gray-900 dark:text-gray-100">
                  Consulta DataJud / CNJ
                </h3>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-0.5">
                  Consulte processos nos tribunais federais e importe os resultados como precatorios.
                </p>
              </div>
            </div>
          </Card>
          <CrawlerSearch onImport={handleImport} />
        </div>
      )}

      {/* ═══ Modal Resultado ═══ */}
      <Modal
        open={showResult}
        onClose={() => setShowResult(false)}
        title="Resultado do Processamento"
      >
        {resultado && <ResultadoContent resultado={resultado} />}
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setShowResult(false)}>
            Fechar
          </Button>
          <Button
            onClick={() => {
              setShowResult(false);
              setSubView("relatorio");
            }}
          >
            <FileBarChart size={16} />
            Ver Relatorio
          </Button>
        </div>
      </Modal>

      {/* ═══ Modal Importar Precatorio (DataJud) ═══ */}
      <Modal
        open={!!importData}
        onClose={() => setImportData(null)}
        title="Importar Precatorio"
      >
        <PrecatorioForm
          initialData={importData}
          onSubmit={handleSubmitImport}
          onCancel={() => setImportData(null)}
          loading={saving}
        />
      </Modal>
    </div>
  );
}

// ── Sub-components ──────────────────────────────────────

function TabButton({ active, onClick, icon: Icon, label, badge }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-colors ${
        active
          ? "bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 shadow-sm"
          : "text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-200"
      }`}
    >
      <Icon size={16} />
      {label}
      {badge != null && (
        <span className="bg-primary-100 dark:bg-primary-900/40 text-primary-700 dark:text-primary-300 text-xs font-medium px-1.5 py-0.5 rounded-full">
          {badge}
        </span>
      )}
    </button>
  );
}

function SubTabButton({ active, onClick, icon: Icon, label }) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors -mb-px ${
        active
          ? "border-primary-500 text-primary-600 dark:text-primary-400"
          : "border-transparent text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300 hover:border-gray-300 dark:hover:border-gray-600"
      }`}
    >
      <Icon size={15} />
      {label}
    </button>
  );
}

function DownloadRow({ dl }) {
  const statusConfig = {
    sucesso: {
      bg: "bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400",
      icon: CheckCircle2,
    },
    erro: {
      bg: "bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400",
      icon: XCircle,
    },
    processando: {
      bg: "bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400",
      icon: RefreshCw,
    },
  };

  const config = statusConfig[dl.status] || statusConfig.processando;
  const StatusIcon = config.icon;

  const dataFormatada = dl.created_at
    ? new Date(dl.created_at).toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "";

  return (
    <div className="flex items-center gap-2.5 p-2 bg-gray-50 dark:bg-gray-700/30 rounded-lg text-sm">
      <StatusIcon size={14} className={config.bg.split(" ").slice(2).join(" ")} />
      <span className="font-medium text-gray-700 dark:text-gray-300">{dl.data_diario}</span>
      <Badge variant="default" className="text-xs">
        {dl.caderno}
      </Badge>
      {dl.status === "sucesso" && (
        <span className="text-xs text-gray-500">
          {dl.total_publicacoes} matches ({dl.novas} pag.)
        </span>
      )}
      {dl.status === "erro" && dl.erro_detalhe && (
        <span className="text-xs text-red-500 truncate max-w-[200px]" title={dl.erro_detalhe}>
          {dl.erro_detalhe}
        </span>
      )}
      <span className="text-xs text-gray-400 ml-auto">{dataFormatada}</span>
    </div>
  );
}

/**
 * ResultadoContent — mostra resultado do processamento (precatorios encontrados).
 */
function ResultadoContent({ resultado }) {
  const {
    total_paginas,
    paginas_com_match,
    total_matches,
    paginas,
    mensagem,
    status,
    resultados_por_caderno,
  } = resultado;

  return (
    <div className="space-y-4">
      {/* Resumo por caderno (quando buscou multiplos) */}
      {resultados_por_caderno && resultados_por_caderno.length > 1 && (
        <div className="space-y-1.5">
          {resultados_por_caderno.map((r) => (
            <div
              key={r.caderno}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm ${
                r.status === "erro"
                  ? "bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800"
                  : (r.paginas_com_match || 0) > 0
                    ? "bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800"
                    : "bg-gray-50 dark:bg-gray-700/30 border border-gray-200 dark:border-gray-700"
              }`}
            >
              <span className="font-mono font-bold text-gray-600 dark:text-gray-400 w-5 text-center">{r.caderno}</span>
              <span className="text-gray-700 dark:text-gray-300">{r.nome}</span>
              {r.status === "erro" ? (
                <span className="text-red-600 dark:text-red-400 text-xs ml-auto">Erro</span>
              ) : (
                <span className="text-xs ml-auto font-medium text-gray-600 dark:text-gray-400">
                  {r.paginas_com_match || 0} despachos
                </span>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Mensagem simples (caderno unico) */}
      {!resultados_por_caderno && mensagem && (
        <div
          className={`p-3 rounded-lg text-sm ${
            status === "ja_processado"
              ? "bg-yellow-50 dark:bg-yellow-900/20 text-yellow-700 dark:text-yellow-400 border border-yellow-200 dark:border-yellow-800"
              : "bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400 border border-blue-200 dark:border-blue-800"
          }`}
        >
          {mensagem}
        </div>
      )}

      {/* Stats resumido */}
      <div className="flex items-center gap-6 px-1">
        <div className="flex items-center gap-2">
          <FileText size={15} className="text-gray-400" />
          <span className="text-sm text-gray-600 dark:text-gray-400">
            <strong className="text-gray-900 dark:text-gray-100">{total_paginas || 0}</strong> páginas analisadas
          </span>
        </div>
        <div className="flex items-center gap-2">
          <Scale size={15} className="text-red-500" />
          <span className="text-sm text-gray-600 dark:text-gray-400">
            <strong className="text-red-600 dark:text-red-400">{paginas_com_match || 0}</strong> despachos de expedição
          </span>
        </div>
      </div>

      {/* Lista resumida de paginas encontradas */}
      {paginas && paginas.length > 0 && (
        <div className="max-h-64 overflow-y-auto space-y-1.5 rounded-lg border border-gray-200 dark:border-gray-700 p-2">
          {paginas.map((pg, i) => {
            const relevantMatches = (pg.matches || []).filter(
              (m) => RELEVANT_CATS.has(m.category)
            );
            const alertMatches = (pg.matches || []).filter(
              (m) => m.category === "ALERT"
            );
            const priority = pg.priority || "MEDIUM";
            return (
              <div
                key={i}
                className="flex items-center gap-2 px-3 py-2 rounded bg-gray-50 dark:bg-gray-700/30 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors"
              >
                {/* Priority badge */}
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${PRIORITY_COLORS[priority] || "bg-gray-400 text-white"}`}>
                  {PRIORITY_LABELS[priority] || priority}
                </span>
                <span className="text-xs font-mono font-bold text-gray-500 dark:text-gray-400 w-10">
                  p.{pg.pagina}
                </span>
                <div className="flex flex-wrap gap-1 flex-1 min-w-0">
                  {relevantMatches.map((m, j) => (
                    <span
                      key={`p${j}`}
                      className={`px-1.5 py-0.5 rounded text-xs font-medium ${CATEGORY_COLORS[m.category] || "bg-gray-100 text-gray-600"}`}
                    >
                      {m.matched_term}
                    </span>
                  ))}
                </div>
                {alertMatches.length > 0 && (
                  <span className="flex items-center gap-1 text-xs text-orange-600 dark:text-orange-400" title={alertMatches.map(m => m.matched_term).join(", ")}>
                    <AlertTriangle size={12} />
                    {alertMatches.length}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      )}

      {(paginas_com_match === 0 || paginas_com_match == null) && !mensagem && !resultados_por_caderno && (
        <p className="text-sm text-gray-500 text-center py-4">
          Nenhum despacho de expedição encontrado neste diário.
        </p>
      )}
    </div>
  );
}

/**
 * RelatorioPageSection — exibe despacho judicial com dados completos.
 * DJEN v2: mostra nº processo, partes, advogados, órgão, inteiro teor.
 * Shift Left: prioridade, badges de TRIGGER/RPV/RENUNCIA e filtro de exclusão.
 */
function RelatorioPageSection({ page, dataBR }) {
  const [expanded, setExpanded] = useState(true);
  const [showFullText, setShowFullText] = useState(false);

  // Dados básicos
  const matches = page.matches || [];
  const fullText = page.texto || "";
  const priority = page.priority || "MEDIUM";
  const hasExclusion = page.has_exclusion || false;
  const hasPositiveCtx = page.has_positive_context || false;

  // Dados DJEN v2 (API Comunica)
  const numProcesso = page.numero_processo || "";
  const partes = page.partes || [];
  const advogados = page.advogados || [];
  const orgaoJulgador = page.orgao_julgador || "";
  const classe = page.classe || "";
  const tipoDoc = page.tipo_documento || "";
  const tipoCom = page.tipo_comunicacao || "";
  const linkDoc = page.link || "";
  const isDJEN = page.caderno === "DJEN" || page.fonte === "DJEN/Comunica";

  // Link: para DJEN usa link do processo; para DJRJ usa PDF do tribunal
  const pageUrl = isDJEN
    ? (linkDoc || null)
    : buildDjrjUrl(dataBR, page.pagina, page.arquivo_origem);

  // Separar matches por tipo
  const relevantMatches = matches.filter((m) => RELEVANT_CATS.has(m.category));
  const alertMatches = matches.filter((m) => m.category === "ALERT");

  // Coletar todos os termos unicos para highlight no texto completo
  const allTerms = [...new Set(matches.map((m) => m.matched_term))];

  return (
    <Card className={`p-0 overflow-hidden ${priority === "HIGH" ? "ring-2 ring-red-300 dark:ring-red-700" : ""}`}>
      {/* Header com prioridade */}
      <div
        className={`px-4 py-2.5 border-b border-gray-200 dark:border-gray-700 cursor-pointer select-none transition-colors ${
          priority === "HIGH"
            ? "bg-red-50 dark:bg-red-900/20 hover:bg-red-100 dark:hover:bg-red-900/30"
            : "bg-gray-50 dark:bg-gray-700/40 hover:bg-gray-100 dark:hover:bg-gray-700/60"
        }`}
        onClick={() => setExpanded(!expanded)}
      >
        <div className="flex items-center gap-2">
          <ChevronDown
            size={14}
            className={`text-gray-400 shrink-0 transition-transform ${expanded ? "" : "-rotate-90"}`}
          />

          {/* Priority badge */}
          <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold shrink-0 ${PRIORITY_COLORS[priority] || "bg-gray-400 text-white"}`}>
            {PRIORITY_LABELS[priority] || priority}
          </span>

          {/* Número do processo (destaque para DJEN) */}
          {numProcesso ? (
            <span className="text-sm font-bold text-gray-900 dark:text-gray-100 font-mono tracking-tight">
              {numProcesso}
            </span>
          ) : pageUrl ? (
            <a
              href={pageUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-sm font-semibold text-primary-600 dark:text-primary-400 hover:underline flex items-center gap-1.5"
            >
              Pág. {page.pagina}
              <ExternalLink size={12} className="opacity-60" />
            </a>
          ) : (
            <span className="text-sm font-semibold text-gray-700 dark:text-gray-300">
              Pág. {page.pagina}
            </span>
          )}

          {page.caderno && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-gray-200 dark:bg-gray-600 text-gray-600 dark:text-gray-300 font-medium">
              {page.caderno}
            </span>
          )}

          {/* Context indicators */}
          {hasPositiveCtx && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400 font-medium" title="Classe judicial desejável">
              ✓ Contexto
            </span>
          )}

          {/* Link externo */}
          {pageUrl && (
            <a
              href={pageUrl}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="text-gray-400 hover:text-primary-500 transition-colors"
              title="Abrir documento"
            >
              <ExternalLink size={13} />
            </a>
          )}

          {/* Badges de tipo à direita */}
          <div className="ml-auto flex items-center gap-1.5 flex-wrap justify-end">
            {relevantMatches.map((m, i) => (
              <span
                key={i}
                className={`px-2 py-0.5 rounded text-xs font-semibold ${CATEGORY_COLORS[m.category] || "bg-gray-100 text-gray-600"}`}
              >
                {m.matched_term}
              </span>
            ))}
            {alertMatches.length > 0 && (
              <span
                className="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-orange-100 dark:bg-orange-900/40 text-orange-700 dark:text-orange-300"
                title={alertMatches.map((m) => m.matched_term).join(", ")}
              >
                <AlertTriangle size={11} />
                {alertMatches.length === 1 ? alertMatches[0].matched_term : `${alertMatches.length} alertas`}
              </span>
            )}
          </div>
        </div>

        {/* Segunda linha: Órgão + Classe (se DJEN) */}
        {isDJEN && (orgaoJulgador || classe) && (
          <div className="flex items-center gap-2 mt-1.5 ml-6 text-xs text-gray-500 dark:text-gray-400">
            {orgaoJulgador && (
              <span className="flex items-center gap-1" title="Órgão Julgador">
                <Building2 size={11} className="opacity-60" />
                {orgaoJulgador}
              </span>
            )}
            {classe && (
              <span className="text-gray-400 dark:text-gray-500">
                · {classe}
              </span>
            )}
            {tipoDoc && (
              <span className="text-gray-400 dark:text-gray-500">
                · {tipoDoc}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Corpo expandido */}
      {expanded && (
        <div className="divide-y divide-gray-100 dark:divide-gray-700/50">
          {/* Metadados: Partes + Advogados (se DJEN) */}
          {isDJEN && (partes.length > 0 || advogados.length > 0) && (
            <div className="px-4 py-2.5 bg-gray-50/50 dark:bg-gray-800/30">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {/* Partes */}
                {partes.length > 0 && (
                  <div>
                    <div className="flex items-center gap-1.5 mb-1">
                      <User size={12} className="text-gray-400" />
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                        Partes
                      </span>
                    </div>
                    <div className="space-y-0.5">
                      {partes.map((p, i) => (
                        <p key={i} className="text-xs text-gray-700 dark:text-gray-300">
                          {p}
                        </p>
                      ))}
                    </div>
                  </div>
                )}
                {/* Advogados */}
                {advogados.length > 0 && (
                  <div>
                    <div className="flex items-center gap-1.5 mb-1">
                      <Briefcase size={12} className="text-gray-400" />
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
                        Advogados
                      </span>
                    </div>
                    <div className="space-y-0.5">
                      {advogados.map((a, i) => (
                        <p key={i} className="text-xs text-gray-700 dark:text-gray-300">
                          {a}
                        </p>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Texto / Inteiro Teor */}
          <div className="px-4 py-3">
            {fullText ? (
              <div>
                <div className={`text-sm text-gray-700 dark:text-gray-300 leading-relaxed whitespace-pre-wrap ${showFullText ? "" : "max-h-[120px] overflow-hidden relative"}`}>
                  <HighlightMultipleTerms text={fullText} terms={allTerms} />
                  {!showFullText && fullText.length > 200 && (
                    <div className="absolute bottom-0 left-0 right-0 h-16 bg-gradient-to-t from-white dark:from-gray-800 to-transparent" />
                  )}
                </div>
                {fullText.length > 200 && (
                  <button
                    onClick={() => setShowFullText(!showFullText)}
                    className="mt-2 text-xs text-primary-600 dark:text-primary-400 hover:underline flex items-center gap-1"
                  >
                    <FileSearch size={12} />
                    {showFullText ? "Recolher texto" : `Ver inteiro teor completo (${fullText.length.toLocaleString()} caracteres)`}
                  </button>
                )}
              </div>
            ) : (
              /* Fallback: mostrar snippets se nao tiver texto completo */
              <div className="space-y-2">
                {matches.filter(m => m.context_snippet).map((match, i) => (
                  <div key={i}>
                    <p className="text-sm text-gray-700 dark:text-gray-300 leading-relaxed">
                      <HighlightTerm text={match.context_snippet} term={match.matched_term} />
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

/**
 * HighlightMultipleTerms — destaca multiplos termos no texto completo da pagina.
 */
function HighlightMultipleTerms({ text, terms }) {
  if (!text || !terms || terms.length === 0) return <>{text}</>;

  try {
    // Escapar chars especiais e ordenar por tamanho (maior primeiro para match correto)
    const sortedTerms = [...terms].sort((a, b) => b.length - a.length);
    const escapedTerms = sortedTerms.map((t) =>
      t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
    );
    const re = new RegExp(`(${escapedTerms.join("|")})`, "gi");
    const parts = text.split(re);

    return (
      <>
        {parts.map((part, i) =>
          re.test(part) ? (
            <mark
              key={i}
              className="bg-yellow-200 dark:bg-yellow-700 text-gray-900 dark:text-yellow-100 rounded px-0.5 font-bold"
            >
              {part}
            </mark>
          ) : (
            <span key={i}>{part}</span>
          )
        )}
      </>
    );
  } catch {
    return <>{text}</>;
  }
}

/**
 * HighlightTerm — destaca o termo encontrado dentro do snippet de contexto.
 */
function HighlightTerm({ text, term }) {
  if (!text || !term) return <>{text}</>;

  try {
    // Escapar chars especiais de regex no termo
    const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const re = new RegExp(`(${escaped})`, "gi");
    const parts = text.split(re);

    return (
      <>
        {parts.map((part, i) =>
          re.test(part) ? (
            <mark
              key={i}
              className="bg-yellow-200 dark:bg-yellow-700 text-gray-900 dark:text-yellow-100 rounded px-0.5 font-semibold"
            >
              {part}
            </mark>
          ) : (
            <span key={i}>{part}</span>
          )
        )}
      </>
    );
  } catch {
    return <>{text}</>;
  }
}

function StatCard({ label, value, icon: Icon, color }) {
  const colors = {
    blue: "bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400",
    green: "bg-green-50 dark:bg-green-900/20 text-green-600 dark:text-green-400",
    yellow: "bg-yellow-50 dark:bg-yellow-900/20 text-yellow-600 dark:text-yellow-400",
    red: "bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400",
  };

  return (
    <div className={`flex items-center gap-3 p-3 rounded-lg ${colors[color]}`}>
      <Icon size={20} />
      <div>
        <p className="text-2xl font-bold">{value}</p>
        <p className="text-xs opacity-80">{label}</p>
      </div>
    </div>
  );
}
