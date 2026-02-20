import { useState, useMemo } from "react";
import { useNavigate } from "react-router";
import { Eye, Pencil, Trash2, ChevronLeft, ChevronRight, Search } from "lucide-react";
import Badge from "./ui/Badge";
import Select from "./ui/Select";
import Spinner from "./ui/Spinner";
import { formatCurrency, formatDate, formatCpfCnpj } from "../utils/formatters";
import { STATUS_OPTIONS } from "../utils/constants";

export default function PrecatorioTable({
  items = [],
  total = 0,
  skip = 0,
  limit = 10,
  loading = false,
  onPageChange,
  onEdit,
  onDelete,
  compact = false,
}) {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const filtered = useMemo(() => {
    let result = items;
    if (search) {
      const q = search.toLowerCase();
      result = result.filter(
        (p) =>
          p.numero_processo?.toLowerCase().includes(q) ||
          p.beneficiario?.toLowerCase().includes(q) ||
          p.cpf_cnpj?.replace(/\D/g, "").includes(q.replace(/\D/g, ""))
      );
    }
    if (statusFilter) {
      result = result.filter((p) => p.status === statusFilter);
    }
    return result;
  }, [items, search, statusFilter]);

  const page = Math.floor(skip / limit) + 1;
  const totalPages = Math.ceil(total / limit) || 1;

  return (
    <div>
      {/* Filtros */}
      {!compact && (
        <div className="flex flex-col sm:flex-row gap-3 mb-4">
          <div className="relative flex-1">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              placeholder="Buscar por processo, beneficiário ou CPF/CNPJ..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>
          <Select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            options={[{ value: "", label: "Todos os status" }, ...STATUS_OPTIONS]}
            className="w-full sm:w-48"
          />
        </div>
      )}

      {/* Tabela */}
      <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
        <table className="w-full text-sm">
          <thead className="bg-gray-50 dark:bg-gray-800/50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">Processo</th>
              <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">Beneficiário</th>
              {!compact && (
                <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400 hidden md:table-cell">CPF/CNPJ</th>
              )}
              <th className="px-4 py-3 text-right font-medium text-gray-500 dark:text-gray-400">Valor</th>
              <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400 hidden sm:table-cell">Tribunal</th>
              <th className="px-4 py-3 text-left font-medium text-gray-500 dark:text-gray-400">Status</th>
              {!compact && (
                <th className="px-4 py-3 text-center font-medium text-gray-500 dark:text-gray-400">Ações</th>
              )}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
            {loading ? (
              <tr>
                <td colSpan={compact ? 5 : 7} className="py-12 text-center">
                  <Spinner size={28} className="mx-auto" />
                </td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={compact ? 5 : 7} className="py-12 text-center text-gray-500 dark:text-gray-400">
                  Nenhum precatório encontrado
                </td>
              </tr>
            ) : (
              filtered.map((p) => (
                <tr
                  key={p.id}
                  className="hover:bg-gray-50 dark:hover:bg-gray-800/50 cursor-pointer transition-colors"
                  onClick={() => navigate(`/precatorios/${p.id}`)}
                >
                  <td className="px-4 py-3 font-mono text-xs text-gray-900 dark:text-gray-100">
                    {p.numero_processo}
                  </td>
                  <td className="px-4 py-3 text-gray-900 dark:text-gray-100">{p.beneficiario}</td>
                  {!compact && (
                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400 hidden md:table-cell">
                      {formatCpfCnpj(p.cpf_cnpj)}
                    </td>
                  )}
                  <td className="px-4 py-3 text-right font-medium text-gray-900 dark:text-gray-100">
                    {formatCurrency(p.valor)}
                  </td>
                  <td className="px-4 py-3 text-gray-500 dark:text-gray-400 hidden sm:table-cell">
                    {p.tribunal}
                  </td>
                  <td className="px-4 py-3">
                    <Badge status={p.status} />
                  </td>
                  {!compact && (
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-center gap-1">
                        <button
                          onClick={(e) => { e.stopPropagation(); navigate(`/precatorios/${p.id}`); }}
                          className="p-1.5 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700"
                          title="Ver detalhes"
                        >
                          <Eye size={16} className="text-gray-500" />
                        </button>
                        <button
                          onClick={(e) => { e.stopPropagation(); onEdit?.(p); }}
                          className="p-1.5 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-700"
                          title="Editar"
                        >
                          <Pencil size={16} className="text-gray-500" />
                        </button>
                        <button
                          onClick={(e) => { e.stopPropagation(); onDelete?.(p); }}
                          className="p-1.5 rounded-lg hover:bg-red-50 dark:hover:bg-red-900/20"
                          title="Excluir"
                        >
                          <Trash2 size={16} className="text-red-500" />
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Paginação */}
      {!compact && totalPages > 1 && (
        <div className="flex items-center justify-between mt-4">
          <p className="text-sm text-gray-500 dark:text-gray-400">
            {skip + 1}–{Math.min(skip + limit, total)} de {total}
          </p>
          <div className="flex gap-1">
            <button
              onClick={() => onPageChange?.(Math.max(0, skip - limit))}
              disabled={page === 1}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30"
            >
              <ChevronLeft size={18} />
            </button>
            <button
              onClick={() => onPageChange?.(skip + limit)}
              disabled={page >= totalPages}
              className="p-2 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 disabled:opacity-30"
            >
              <ChevronRight size={18} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
