import { useState, useEffect } from "react";
import { Search, Download, Scale, FileText, Info, ExternalLink } from "lucide-react";
import Button from "./ui/Button";
import Input from "./ui/Input";
import Card from "./ui/Card";
import Spinner from "./ui/Spinner";
import Badge from "./ui/Badge";
import { formatCurrency, formatDate } from "../utils/formatters";
import * as precatoriosApi from "../api/precatorios";

function categorizeTribunal(sigla) {
  if (sigla.startsWith("TJ")) return "TJs (Estaduais)";
  if (sigla.startsWith("TRT")) return "TRTs (Trabalho)";
  if (sigla.startsWith("TRF")) return "TRFs (Federais)";
  return "Tribunais Superiores";
}

export default function CrawlerSearch({ onImport }) {
  const [tribunais, setTribunais] = useState([]);
  const [termo, setTermo] = useState("");
  const [tribunal, setTribunal] = useState("TRF1");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [expandedRow, setExpandedRow] = useState(null);

  useEffect(() => {
    precatoriosApi.getTribunais().then((data) => {
      setTribunais(data.tribunais || []);
      if (data.tribunais?.length) setTribunal(data.tribunais[0]);
    });
  }, []);

  function buildTribunalOptions() {
    const groups = {};
    tribunais.forEach((t) => {
      const cat = categorizeTribunal(t);
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push(t);
    });
    const order = [
      "Tribunais Superiores",
      "TRFs (Federais)",
      "TJs (Estaduais)",
      "TRTs (Trabalho)",
    ];
    const options = [];
    order.forEach((cat) => {
      if (groups[cat]?.length) {
        options.push({ group: cat, items: groups[cat] });
      }
    });
    return options;
  }

  async function handleSearch(e) {
    e.preventDefault();
    if (termo.length < 5) {
      setError("O termo deve ter no mínimo 5 caracteres");
      return;
    }
    setLoading(true);
    setError("");
    setResult(null);
    setExpandedRow(null);
    try {
      const data = await precatoriosApi.buscar(termo, tribunal);
      setResult(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Erro na busca. Verifique sua conexão.");
    } finally {
      setLoading(false);
    }
  }

  const tribunalOptions = buildTribunalOptions();

  return (
    <div className="space-y-6">
      {/* Info banner */}
      <Card className="p-4 border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20">
        <div className="flex items-start gap-3">
          <Info size={20} className="text-blue-500 mt-0.5 shrink-0" />
          <div className="text-sm text-blue-700 dark:text-blue-300">
            <p className="font-medium mb-1">Consulta via API DataJud/CNJ</p>
            <p className="text-blue-600 dark:text-blue-400">
              Busca dados reais de processos judiciais no Conselho Nacional de Justiça.
              Digite o número do processo (ex: 0000832-35.2018.4.01.3202) ou termo de busca.
            </p>
          </div>
        </div>
      </Card>

      {/* Search form */}
      <Card className="p-6">
        <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-4 flex items-center gap-2">
          <Scale size={16} />
          Consultar Processos nos Tribunais
        </h3>
        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-3">
          <Input
            className="flex-1"
            placeholder="Número do processo (ex: 0000832-35.2018.4.01.3202)"
            value={termo}
            onChange={(e) => setTermo(e.target.value)}
            error={error}
          />
          <select
            value={tribunal}
            onChange={(e) => setTribunal(e.target.value)}
            className="px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 text-sm text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-blue-500 focus:border-blue-500 sm:w-44"
          >
            {tribunalOptions.map((group) => (
              <optgroup key={group.group} label={group.group}>
                {group.items.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          <Button type="submit" disabled={loading} className="sm:w-auto">
            {loading ? <Spinner size={18} /> : <Search size={18} />}
            Buscar
          </Button>
        </form>
      </Card>

      {/* Results */}
      {result && (
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-2">
              <FileText size={16} />
              Resultados ({result.quantidade})
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Tribunal: {result.tribunal} | Fonte: DataJud/CNJ
            </p>
          </div>

          {result.quantidade === 0 ? (
            <div className="text-center py-12">
              <Scale size={48} className="mx-auto text-gray-300 dark:text-gray-600 mb-4" />
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Nenhum processo encontrado para "<strong>{result.termo}</strong>" no {result.tribunal}
              </p>
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-2">
                Verifique o número do processo e o tribunal selecionado
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 dark:bg-gray-800/50">
                  <tr>
                    <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">
                      Processo
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">
                      Classe / Assunto
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400 hidden md:table-cell">
                      Órgão Julgador
                    </th>
                    <th className="px-4 py-3 text-right font-medium text-gray-500 dark:text-gray-400">
                      Valor
                    </th>
                    <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400 hidden md:table-cell">
                      Ajuizamento
                    </th>
                    <th className="px-4 py-3 text-center font-medium text-gray-500 dark:text-gray-400">
                      Ação
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                  {result.resultados.map((r, i) => (
                    <>
                      <tr
                        key={i}
                        className="hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer"
                        onClick={() => setExpandedRow(expandedRow === i ? null : i)}
                      >
                        <td className="px-4 py-3">
                          <span className="font-mono text-xs text-gray-900 dark:text-gray-100 block">
                            {r.numero_processo}
                          </span>
                          <span className="text-xs text-gray-400">{r.tribunal}</span>
                          {r.grau && (
                            <Badge variant="info" className="ml-2 text-[10px]">
                              {r.grau}
                            </Badge>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span className="text-gray-900 dark:text-gray-100 text-xs block font-medium">
                            {r.beneficiario}
                          </span>
                          {r.assuntos?.length > 0 && (
                            <span className="text-[11px] text-gray-400 block mt-0.5 truncate max-w-[200px]">
                              {r.assuntos.join(", ")}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs hidden md:table-cell">
                          {r.vara || "\u2014"}
                        </td>
                        <td className="px-4 py-3 text-right font-medium text-gray-900 dark:text-gray-100 text-xs">
                          {r.valor > 0 ? formatCurrency(r.valor) : "\u2014"}
                        </td>
                        <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs hidden md:table-cell">
                          {formatDate(r.data_publicacao)}
                        </td>
                        <td className="px-4 py-3 text-center">
                          <div className="flex items-center justify-center gap-1">
                            {/* Link para o portal do tribunal */}
                            {r.link_tribunal?.url && (
                              <a
                                href={r.link_tribunal.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="inline-flex items-center gap-1 px-2 py-1.5 rounded-lg text-xs font-medium text-blue-600 dark:text-blue-400 hover:bg-blue-50 dark:hover:bg-blue-900/30 transition-colors"
                                title={
                                  r.link_tribunal.tipo === "direct"
                                    ? `Abrir processo no ${r.link_tribunal.tribunal_nome}`
                                    : `Consultar no portal do ${r.link_tribunal.tribunal_nome}`
                                }
                              >
                                <ExternalLink size={14} />
                                {r.link_tribunal.tipo === "direct" ? "Abrir" : "Portal"}
                              </a>
                            )}
                            <Button
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                onImport?.(r);
                              }}
                              title="Importar para o sistema"
                            >
                              <Download size={14} />
                              Importar
                            </Button>
                          </div>
                        </td>
                      </tr>
                      {/* Expanded details row */}
                      {expandedRow === i && (
                        <tr key={`${i}-detail`} className="bg-gray-50 dark:bg-gray-800/30">
                          <td colSpan={6} className="px-6 py-4">
                            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
                              <div>
                                <span className="font-medium text-gray-500 dark:text-gray-400 block mb-1">
                                  Classe Processual
                                </span>
                                <span className="text-gray-900 dark:text-gray-100">
                                  {r.classe || "Não informado"}
                                </span>
                              </div>
                              <div>
                                <span className="font-medium text-gray-500 dark:text-gray-400 block mb-1">
                                  Tribunal
                                </span>
                                <span className="text-gray-900 dark:text-gray-100">
                                  {r.link_tribunal?.tribunal_nome || r.tribunal}
                                </span>
                              </div>
                              <div>
                                <span className="font-medium text-gray-500 dark:text-gray-400 block mb-1">
                                  Grau
                                </span>
                                <span className="text-gray-900 dark:text-gray-100">
                                  {r.grau || "Não informado"}
                                </span>
                              </div>
                              <div>
                                <span className="font-medium text-gray-500 dark:text-gray-400 block mb-1">
                                  Órgão Julgador
                                </span>
                                <span className="text-gray-900 dark:text-gray-100">
                                  {r.vara || "Não informado"}
                                </span>
                              </div>
                              {r.assuntos?.length > 0 && (
                                <div className="sm:col-span-2 lg:col-span-4">
                                  <span className="font-medium text-gray-500 dark:text-gray-400 block mb-1">
                                    Assuntos
                                  </span>
                                  <div className="flex flex-wrap gap-1">
                                    {r.assuntos.map((a, j) => (
                                      <Badge key={j} variant="default" className="text-[10px]">
                                        {a}
                                      </Badge>
                                    ))}
                                  </div>
                                </div>
                              )}
                              {/* Link para o tribunal */}
                              {r.link_tribunal?.url && (
                                <div className="sm:col-span-2 lg:col-span-4 pt-2 border-t border-gray-200 dark:border-gray-700">
                                  <a
                                    href={r.link_tribunal.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="inline-flex items-center gap-2 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 font-medium transition-colors"
                                  >
                                    <ExternalLink size={14} />
                                    {r.link_tribunal.tipo === "direct" ? (
                                      <>Abrir processo no portal do {r.link_tribunal.tribunal_nome}</>
                                    ) : (
                                      <>
                                        Consultar no portal do {r.link_tribunal.tribunal_nome}
                                        <span className="text-gray-400 dark:text-gray-500 font-normal">
                                          (cole o número do processo na busca)
                                        </span>
                                      </>
                                    )}
                                  </a>
                                </div>
                              )}
                            </div>
                          </td>
                        </tr>
                      )}
                    </>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
