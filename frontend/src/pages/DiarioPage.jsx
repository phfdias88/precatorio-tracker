import { useState, useCallback, useRef } from "react";
import {
  Upload,
  FileText,
  AlertTriangle,
  RefreshCw,
  CheckCircle2,
  XCircle,
  Download,
  Calendar,
  BookOpen,
  Clock,
  Tag,
} from "lucide-react";
import Card from "../components/ui/Card";
import Button from "../components/ui/Button";
import Badge from "../components/ui/Badge";
import Spinner from "../components/ui/Spinner";
import Modal from "../components/ui/Modal";
import {
  uploadPdf,
  processarTexto,
  buscarDiario,
  listarDownloads,
} from "../api/diario";

const CADERNOS = [
  { codigo: "A", nome: "Administrativo", ativo: true },
  { codigo: "E", nome: "Editais e Leiloes", ativo: true },
  { codigo: "S", nome: "Judicial 2a Instancia", ativo: false },
  { codigo: "C", nome: "Judicial 1a Instancia (Capital)", ativo: false },
  { codigo: "I", nome: "Judicial 1a Instancia (Interior)", ativo: false },
];

// Cores por categoria de keyword match
const CATEGORY_COLORS = {
  PRECATORIO: "bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300",
  RPV: "bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300",
  ALERT: "bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300",
  COMPOUND: "bg-amber-100 dark:bg-amber-900/40 text-amber-700 dark:text-amber-300",
  FINANCIAL: "bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300",
};

function formatDateBR(isoDate) {
  if (!isoDate) return "";
  const [y, m, d] = isoDate.split("-");
  return `${d}/${m}/${y}`;
}

function todayISO() {
  return new Date().toISOString().split("T")[0];
}

export default function DiarioPage() {
  // Tab state
  const [tab, setTab] = useState("buscar");

  // Buscar Diario state
  const [dataBusca, setDataBusca] = useState(todayISO());
  const [caderno, setCaderno] = useState("A");
  const [forcar, setForcar] = useState(false);
  const [buscando, setBuscando] = useState(false);
  const [etapaBusca, setEtapaBusca] = useState("");

  // Upload state
  const [uploading, setUploading] = useState(false);
  const [resultado, setResultado] = useState(null);
  const [error, setError] = useState(null);
  const fileRef = useRef(null);

  // Texto state
  const [texto, setTexto] = useState("");
  const [nomeArquivo, setNomeArquivo] = useState("");
  const [processando, setProcessando] = useState(false);

  // Downloads history
  const [downloads, setDownloads] = useState([]);
  const [downloadsTotal, setDownloadsTotal] = useState(0);

  // Result modal
  const [showResult, setShowResult] = useState(false);

  // Buscar Diario
  const handleBuscarDiario = useCallback(async () => {
    if (!dataBusca) {
      setError("Selecione uma data.");
      return;
    }

    const dataBR = formatDateBR(dataBusca);
    setBuscando(true);
    setError(null);
    setResultado(null);
    setEtapaBusca("Baixando PDF do DJRJ...");

    try {
      const res = await buscarDiario(dataBR, caderno, forcar);
      setResultado(res);
      setShowResult(true);
      setEtapaBusca("");
      fetchDownloads();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(detail || "Erro ao buscar diario. Tente novamente.");
    } finally {
      setBuscando(false);
      setEtapaBusca("");
    }
  }, [dataBusca, caderno, forcar]);

  // Upload PDF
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
      setError(
        err.response?.data?.detail || "Erro ao processar PDF. Tente novamente."
      );
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }, []);

  // Processar Texto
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
      setError(
        err.response?.data?.detail || "Erro ao processar texto. Tente novamente."
      );
    } finally {
      setProcessando(false);
    }
  }, [texto, nomeArquivo]);

  // Listar Downloads
  const fetchDownloads = useCallback(async () => {
    try {
      const res = await listarDownloads(0, 50);
      setDownloads(res.items);
      setDownloadsTotal(res.total);
    } catch {
      // silent
    }
  }, []);

  // Auto-fetch when switching tabs
  const handleTabChange = (newTab) => {
    setTab(newTab);
    setError(null);
    if (newTab === "buscar") {
      fetchDownloads();
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900 dark:text-gray-100">
          Diario de Justica
        </h1>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Busque automaticamente PDFs do DJRJ ou faca upload manual
        </p>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-100 dark:bg-gray-800 p-1 rounded-lg w-fit">
        <TabButton
          active={tab === "buscar"}
          onClick={() => handleTabChange("buscar")}
          icon={Download}
          label="Buscar Diario"
        />
        <TabButton
          active={tab === "upload"}
          onClick={() => handleTabChange("upload")}
          icon={Upload}
          label="Upload PDF"
        />
        <TabButton
          active={tab === "texto"}
          onClick={() => handleTabChange("texto")}
          icon={FileText}
          label="Colar Texto"
        />
      </div>

      {/* Error */}
      {error && (
        <div className="flex items-center gap-2 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg text-red-700 dark:text-red-400 text-sm">
          <XCircle size={16} />
          {error}
          <button
            onClick={() => setError(null)}
            className="ml-auto text-red-400 hover:text-red-600"
          >
            ×
          </button>
        </div>
      )}

      {/* Buscar Diario Tab */}
      {tab === "buscar" && (
        <div className="space-y-4">
          <Card className="p-6">
            <BuscarDiarioSection
              dataBusca={dataBusca}
              caderno={caderno}
              forcar={forcar}
              buscando={buscando}
              etapaBusca={etapaBusca}
              onDataChange={setDataBusca}
              onCadernoChange={setCaderno}
              onForcarChange={setForcar}
              onSubmit={handleBuscarDiario}
            />
          </Card>

          {/* Downloads History */}
          {downloads.length > 0 && (
            <Card className="p-4">
              <div className="flex items-center gap-2 mb-3">
                <Clock size={16} className="text-gray-400" />
                <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                  Downloads Recentes
                </h3>
                <span className="text-xs text-gray-400 ml-auto">
                  {downloadsTotal} registro(s)
                </span>
              </div>
              <div className="space-y-2 max-h-60 overflow-y-auto">
                {downloads.map((dl) => (
                  <DownloadRow key={dl.id} dl={dl} />
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* Upload Tab */}
      {tab === "upload" && (
        <Card className="p-6">
          <UploadSection
            uploading={uploading}
            fileRef={fileRef}
            onUpload={handleUpload}
          />
        </Card>
      )}

      {/* Texto Tab */}
      {tab === "texto" && (
        <Card className="p-6">
          <TextoSection
            texto={texto}
            nomeArquivo={nomeArquivo}
            processando={processando}
            onTextoChange={setTexto}
            onNomeChange={setNomeArquivo}
            onSubmit={handleProcessarTexto}
          />
        </Card>
      )}

      {/* Modal de Resultado */}
      <Modal
        open={showResult}
        onClose={() => setShowResult(false)}
        title="Resultado do Processamento"
      >
        {resultado && <ResultadoContent resultado={resultado} />}
        <div className="mt-4 flex justify-end">
          <Button
            variant="secondary"
            onClick={() => setShowResult(false)}
          >
            Fechar
          </Button>
        </div>
      </Modal>
    </div>
  );
}

// ── Sub-components ──────────────────────────────────────

function TabButton({ active, onClick, icon: Icon, label }) {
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
    </button>
  );
}

function BuscarDiarioSection({
  dataBusca,
  caderno,
  forcar,
  buscando,
  etapaBusca,
  onDataChange,
  onCadernoChange,
  onForcarChange,
  onSubmit,
}) {
  return (
    <div className="space-y-5">
      <div>
        <h3 className="font-semibold text-gray-900 dark:text-gray-100">
          Buscar Diario Automaticamente
        </h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Selecione a data e o caderno. O sistema baixa o PDF do TJRJ e busca
          palavras-chave de precatorios e RPVs automaticamente.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
            <Calendar size={14} className="inline mr-1" />
            Data do Diario
          </label>
          <input
            type="date"
            value={dataBusca}
            onChange={(e) => onDataChange(e.target.value)}
            max={todayISO()}
            className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
            <BookOpen size={14} className="inline mr-1" />
            Caderno
          </label>
          <select
            value={caderno}
            onChange={(e) => onCadernoChange(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
          >
            {CADERNOS.map((c) => (
              <option key={c.codigo} value={c.codigo}>
                {c.codigo} — {c.nome}{c.ativo ? "" : " (descontinuado)"}
              </option>
            ))}
          </select>
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-300 cursor-pointer">
        <input
          type="checkbox"
          checked={forcar}
          onChange={(e) => onForcarChange(e.target.checked)}
          className="rounded border-gray-300 text-primary-600 focus:ring-primary-500"
        />
        <RefreshCw size={14} className="text-gray-400" />
        Reprocessar (forcar download mesmo que ja processado)
      </label>

      <Button
        onClick={onSubmit}
        disabled={buscando || !dataBusca}
        className="w-full sm:w-auto"
      >
        {buscando ? (
          <>
            <Spinner size={16} />
            {etapaBusca || "Processando..."}
          </>
        ) : (
          <>
            <Download size={16} />
            Buscar e Processar
          </>
        )}
      </Button>

      <div className="flex items-start gap-2 p-3 bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg">
        <BookOpen size={16} className="text-blue-500 mt-0.5 shrink-0" />
        <div className="text-xs text-blue-700 dark:text-blue-300">
          <p className="font-medium">Como funciona</p>
          <p className="mt-0.5">
            O sistema baixa o PDF completo do Diario de Justica do RJ para a data selecionada,
            e busca palavras-chave relacionadas a precatorios, RPVs, pagamentos e alertas juridicos.
          </p>
          <p className="mt-1 text-blue-500 dark:text-blue-400">
            Dica: Desde 13/11/2024, os cadernos judiciais (S, C, I) migraram para o DJEN.
            Apenas A (Administrativo) e E (Editais) seguem no DJERJ. Selecione apenas dias uteis.
          </p>
        </div>
      </div>
    </div>
  );
}

function DownloadRow({ dl }) {
  const statusColors = {
    sucesso: "bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-400",
    erro: "bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-400",
    processando: "bg-yellow-100 dark:bg-yellow-900/30 text-yellow-700 dark:text-yellow-400",
  };

  const cadernoNome = CADERNOS.find((c) => c.codigo === dl.caderno)?.nome || dl.caderno;
  const dataFormatada = dl.created_at
    ? new Date(dl.created_at).toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "";

  return (
    <div className="flex items-center gap-3 p-2 bg-gray-50 dark:bg-gray-700/30 rounded-lg text-sm">
      <span className={`px-2 py-0.5 rounded text-xs font-medium ${statusColors[dl.status] || ""}`}>
        {dl.status}
      </span>
      <span className="text-gray-700 dark:text-gray-300 font-medium">
        {dl.data_diario}
      </span>
      <Badge variant="default">{dl.caderno} — {cadernoNome}</Badge>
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

function UploadSection({ uploading, fileRef, onUpload }) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-semibold text-gray-900 dark:text-gray-100">
          Upload de PDF do Diario de Justica
        </h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Envie um PDF do DJRJ manualmente caso a busca automatica nao funcione.
        </p>
      </div>

      <div
        className={`relative border-2 border-dashed rounded-xl p-8 text-center transition-colors ${
          uploading
            ? "border-primary-300 bg-primary-50/50 dark:border-primary-700 dark:bg-primary-900/10"
            : "border-gray-300 dark:border-gray-600 hover:border-primary-400 dark:hover:border-primary-600"
        }`}
      >
        {uploading ? (
          <div className="space-y-3">
            <Spinner size={32} className="mx-auto" />
            <p className="text-sm text-gray-600 dark:text-gray-400">
              Processando PDF... Isso pode levar alguns segundos.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            <Upload
              size={40}
              className="mx-auto text-gray-400 dark:text-gray-500"
            />
            <div>
              <label className="cursor-pointer">
                <span className="text-primary-600 dark:text-primary-400 font-medium hover:underline">
                  Selecione um arquivo PDF
                </span>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf"
                  onChange={onUpload}
                  className="hidden"
                />
              </label>
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                PDF ate 100 MB
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function TextoSection({
  texto,
  nomeArquivo,
  processando,
  onTextoChange,
  onNomeChange,
  onSubmit,
}) {
  return (
    <div className="space-y-4">
      <div>
        <h3 className="font-semibold text-gray-900 dark:text-gray-100">
          Processar Texto do Diario
        </h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
          Cole diretamente o texto de um Diario de Justica para busca de keywords.
        </p>
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Nome de referencia (opcional)
        </label>
        <input
          type="text"
          value={nomeArquivo}
          onChange={(e) => onNomeChange(e.target.value)}
          placeholder="Ex: djrj_2025_02_10"
          className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
        />
      </div>

      <div>
        <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Texto do Diario
        </label>
        <textarea
          value={texto}
          onChange={(e) => onTextoChange(e.target.value)}
          rows={12}
          placeholder="Cole aqui o texto do Diario de Justica..."
          className="w-full px-3 py-2 text-sm border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-primary-500 focus:border-primary-500 font-mono"
        />
        <p className="text-xs text-gray-400 mt-1">
          {texto.length} caracteres (minimo 50)
        </p>
      </div>

      <Button
        onClick={onSubmit}
        disabled={processando || texto.trim().length < 50}
      >
        {processando ? (
          <>
            <Spinner size={16} />
            Processando...
          </>
        ) : (
          <>
            <FileText size={16} />
            Processar Texto
          </>
        )}
      </Button>
    </div>
  );
}

function ResultadoContent({ resultado }) {
  const { total_paginas, paginas_com_match, total_matches, paginas, mensagem, status } =
    resultado;

  return (
    <div className="space-y-4">
      {/* Mensagem */}
      {mensagem && (
        <div
          className={`p-3 rounded-lg text-sm ${
            status === "ja_processado"
              ? "bg-yellow-50 dark:bg-yellow-900/20 text-yellow-700 dark:text-yellow-400 border border-yellow-200 dark:border-yellow-800"
              : "bg-green-50 dark:bg-green-900/20 text-green-700 dark:text-green-400 border border-green-200 dark:border-green-800"
          }`}
        >
          {mensagem}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-3 gap-3">
        <StatCard
          label="Paginas"
          value={total_paginas || 0}
          icon={FileText}
          color="blue"
        />
        <StatCard
          label="Com match"
          value={paginas_com_match || 0}
          icon={CheckCircle2}
          color="green"
        />
        <StatCard
          label="Total matches"
          value={total_matches || 0}
          icon={Tag}
          color="yellow"
        />
      </div>

      {/* Lista resumida de matches */}
      {paginas && paginas.length > 0 && (
        <div>
          <p className="text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
            Paginas com keywords encontradas:
          </p>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {paginas.map((pg, i) => (
              <div
                key={i}
                className="p-2.5 bg-gray-50 dark:bg-gray-700/50 rounded-lg"
              >
                <div className="flex items-center gap-2 mb-1.5">
                  <span className="text-xs font-semibold text-gray-600 dark:text-gray-400">
                    Pag. {pg.pagina}
                  </span>
                  <span className="text-xs text-gray-400">
                    {pg.matches?.length || 0} match(es)
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(pg.matches || []).map((m, j) => (
                    <span
                      key={j}
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${
                        CATEGORY_COLORS[m.category] || "bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-400"
                      }`}
                    >
                      {m.matched_term}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {(total_matches === 0 || total_matches == null) && !mensagem && (
        <p className="text-sm text-gray-500 text-center py-4">
          Nenhuma keyword de precatorio/RPV encontrada no texto.
        </p>
      )}
    </div>
  );
}

function StatCard({ label, value, icon: Icon, color }) {
  const colors = {
    blue: "bg-blue-50 dark:bg-blue-900/20 text-blue-600 dark:text-blue-400",
    green:
      "bg-green-50 dark:bg-green-900/20 text-green-600 dark:text-green-400",
    yellow:
      "bg-yellow-50 dark:bg-yellow-900/20 text-yellow-600 dark:text-yellow-400",
    red: "bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400",
  };

  return (
    <div
      className={`flex items-center gap-3 p-3 rounded-lg ${colors[color]}`}
    >
      <Icon size={20} />
      <div>
        <p className="text-2xl font-bold">{value}</p>
        <p className="text-xs opacity-80">{label}</p>
      </div>
    </div>
  );
}
