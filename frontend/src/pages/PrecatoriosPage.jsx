import { useState, useEffect, useCallback } from "react";
import { Plus } from "lucide-react";
import Button from "../components/ui/Button";
import Modal from "../components/ui/Modal";
import Card from "../components/ui/Card";
import PrecatorioTable from "../components/PrecatorioTable";
import PrecatorioForm from "../components/PrecatorioForm";
import { usePrecatorios } from "../hooks/usePrecatorios";
import * as api from "../api/precatorios";

export default function PrecatoriosPage() {
  const { items, total, loading, fetch } = usePrecatorios();
  const [skip, setSkip] = useState(0);
  const limit = 10;

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [tribunais, setTribunais] = useState([]);
  const [deleteTarget, setDeleteTarget] = useState(null);

  useEffect(() => {
    fetch(skip, limit);
  }, [fetch, skip]);

  useEffect(() => {
    api.getTribunais().then((d) => setTribunais(d.tribunais || []));
  }, []);

  function openCreate() {
    setEditing(null);
    setModalOpen(true);
  }

  function openEdit(p) {
    setEditing(p);
    setModalOpen(true);
  }

  async function handleSubmit(payload) {
    setSaving(true);
    try {
      if (editing) {
        await api.update(editing.id, payload);
      } else {
        await api.create(payload);
      }
      setModalOpen(false);
      setEditing(null);
      fetch(skip, limit);
    } catch (err) {
      alert(err.response?.data?.detail || "Erro ao salvar");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(p) {
    setDeleteTarget(p);
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    try {
      await api.remove(deleteTarget.id);
      setDeleteTarget(null);
      fetch(skip, limit);
    } catch (err) {
      alert(err.response?.data?.detail || "Erro ao excluir");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-gray-500 dark:text-gray-400">
          {total} precatório(s) cadastrado(s)
        </p>
        <Button onClick={openCreate}>
          <Plus size={18} />
          Novo Precatório
        </Button>
      </div>

      <Card className="p-4">
        <PrecatorioTable
          items={items}
          total={total}
          skip={skip}
          limit={limit}
          loading={loading}
          onPageChange={setSkip}
          onEdit={openEdit}
          onDelete={handleDelete}
        />
      </Card>

      {/* Create/Edit modal */}
      <Modal
        open={modalOpen}
        onClose={() => { setModalOpen(false); setEditing(null); }}
        title={editing ? "Editar Precatório" : "Novo Precatório"}
      >
        <PrecatorioForm
          initialData={editing}
          tribunais={tribunais}
          onSubmit={handleSubmit}
          onCancel={() => { setModalOpen(false); setEditing(null); }}
          loading={saving}
        />
      </Modal>

      {/* Delete confirmation */}
      <Modal
        open={!!deleteTarget}
        onClose={() => setDeleteTarget(null)}
        title="Confirmar Exclusão"
      >
        <p className="text-sm text-gray-600 dark:text-gray-400 mb-6">
          Tem certeza que deseja excluir o precatório{" "}
          <strong>{deleteTarget?.numero_processo}</strong>? Esta ação não pode ser desfeita.
        </p>
        <div className="flex justify-end gap-3">
          <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
            Cancelar
          </Button>
          <Button variant="danger" onClick={confirmDelete}>
            Excluir
          </Button>
        </div>
      </Modal>
    </div>
  );
}
