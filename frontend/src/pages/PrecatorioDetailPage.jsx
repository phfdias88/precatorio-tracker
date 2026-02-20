import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router";
import { ArrowLeft, Pencil, Trash2 } from "lucide-react";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import Badge from "../components/ui/Badge";
import Modal from "../components/ui/Modal";
import Spinner from "../components/ui/Spinner";
import PrecatorioForm from "../components/PrecatorioForm";
import { formatCurrency, formatDate, formatDateTime, formatCpfCnpj } from "../utils/formatters";
import * as api from "../api/precatorios";

export default function PrecatorioDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [precatorio, setPrecatorio] = useState(null);
  const [loading, setLoading] = useState(true);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [tribunais, setTribunais] = useState([]);

  useEffect(() => {
    setLoading(true);
    api.getById(id)
      .then(setPrecatorio)
      .catch(() => navigate("/precatorios", { replace: true }))
      .finally(() => setLoading(false));
  }, [id, navigate]);

  useEffect(() => {
    api.getTribunais().then((d) => setTribunais(d.tribunais || []));
  }, []);

  async function handleUpdate(payload) {
    setSaving(true);
    try {
      const updated = await api.update(id, payload);
      setPrecatorio(updated);
      setEditOpen(false);
    } catch (err) {
      alert(err.response?.data?.detail || "Erro ao atualizar");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    try {
      await api.remove(id);
      navigate("/precatorios", { replace: true });
    } catch (err) {
      alert(err.response?.data?.detail || "Erro ao excluir");
    }
  }

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Spinner size={36} />
      </div>
    );
  }

  if (!precatorio) return null;

  const fields = [
    { label: "Número do Processo", value: precatorio.numero_processo },
    { label: "CPF/CNPJ", value: formatCpfCnpj(precatorio.cpf_cnpj) },
    { label: "Beneficiário", value: precatorio.beneficiario },
    { label: "Valor", value: formatCurrency(precatorio.valor) },
    { label: "Tribunal", value: precatorio.tribunal },
    { label: "Vara", value: precatorio.vara || "—" },
    { label: "Data de Publicação", value: formatDate(precatorio.data_publicacao) },
    { label: "Criado em", value: formatDateTime(precatorio.created_at) },
    { label: "Atualizado em", value: formatDateTime(precatorio.updated_at) },
  ];

  return (
    <div className="space-y-6 max-w-3xl">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Button variant="ghost" onClick={() => navigate("/precatorios")}>
          <ArrowLeft size={18} />
          Voltar
        </Button>
      </div>

      <Card className="p-6">
        <div className="flex items-start justify-between mb-6">
          <div>
            <h2 className="text-lg font-bold text-gray-900 dark:text-white">
              {precatorio.numero_processo}
            </h2>
            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
              {precatorio.beneficiario}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Badge status={precatorio.status} />
            <Button size="sm" variant="secondary" onClick={() => setEditOpen(true)}>
              <Pencil size={14} />
              Editar
            </Button>
            <Button size="sm" variant="danger" onClick={() => setDeleteOpen(true)}>
              <Trash2 size={14} />
            </Button>
          </div>
        </div>

        <dl className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-4">
          {fields.map(({ label, value }) => (
            <div key={label}>
              <dt className="text-xs font-medium text-gray-500 dark:text-gray-400">{label}</dt>
              <dd className="mt-0.5 text-sm font-medium text-gray-900 dark:text-gray-100">{value}</dd>
            </div>
          ))}
        </dl>

        {precatorio.observacoes && (
          <div className="mt-6 pt-4 border-t border-gray-200 dark:border-gray-700">
            <dt className="text-xs font-medium text-gray-500 dark:text-gray-400 mb-1">Observações</dt>
            <dd className="text-sm text-gray-700 dark:text-gray-300 whitespace-pre-wrap">
              {precatorio.observacoes}
            </dd>
          </div>
        )}
      </Card>

      {/* Edit modal */}
      <Modal open={editOpen} onClose={() => setEditOpen(false)} title="Editar Precatório">
        <PrecatorioForm
          initialData={precatorio}
          tribunais={tribunais}
          onSubmit={handleUpdate}
          onCancel={() => setEditOpen(false)}
          loading={saving}
        />
      </Modal>

      {/* Delete confirmation */}
      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Confirmar Exclusão">
        <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
          Tem certeza que deseja excluir o precatório{" "}
          <strong>{precatorio.numero_processo}</strong>? Esta ação não pode ser desfeita.
        </p>
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={() => setDeleteOpen(false)}>
            Cancelar
          </Button>
          <Button variant="danger" onClick={handleDelete}>
            Excluir
          </Button>
        </div>
      </Modal>
    </div>
  );
}
