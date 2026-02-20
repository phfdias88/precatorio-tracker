import { useState, useEffect } from "react";
import Button from "./ui/Button";
import Input from "./ui/Input";
import Select from "./ui/Select";
import { STATUS_OPTIONS } from "../utils/constants";
import { Save } from "lucide-react";

const emptyForm = {
  numero_processo: "",
  cpf_cnpj: "",
  beneficiario: "",
  valor: "",
  tribunal: "TRF1",
  vara: "",
  data_publicacao: "",
  observacoes: "",
  status: "PENDENTE",
};

export default function PrecatorioForm({
  initialData = null,
  tribunais = [],
  onSubmit,
  onCancel,
  loading = false,
}) {
  const isEdit = !!initialData;
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (initialData) {
      setForm({
        numero_processo: initialData.numero_processo || "",
        cpf_cnpj: initialData.cpf_cnpj || "",
        beneficiario: initialData.beneficiario || "",
        valor: initialData.valor?.toString() || "",
        tribunal: initialData.tribunal || "TRF1",
        vara: initialData.vara || "",
        data_publicacao: initialData.data_publicacao
          ? initialData.data_publicacao.slice(0, 10)
          : "",
        observacoes: initialData.observacoes || "",
        status: initialData.status || "PENDENTE",
      });
    } else {
      setForm(emptyForm);
    }
  }, [initialData]);

  function set(field) {
    return (e) => {
      setForm((prev) => ({ ...prev, [field]: e.target.value }));
      setErrors((prev) => ({ ...prev, [field]: "" }));
    };
  }

  function validate() {
    const errs = {};
    if (!form.numero_processo || form.numero_processo.length < 5)
      errs.numero_processo = "Mínimo 5 caracteres";
    if (!form.cpf_cnpj) errs.cpf_cnpj = "Obrigatório";
    else {
      const d = form.cpf_cnpj.replace(/\D/g, "");
      if (d.length !== 11 && d.length !== 14) errs.cpf_cnpj = "CPF (11) ou CNPJ (14) dígitos";
    }
    if (!form.beneficiario || form.beneficiario.length < 2) errs.beneficiario = "Mínimo 2 caracteres";
    if (!form.valor || parseFloat(form.valor) <= 0) errs.valor = "Valor deve ser maior que zero";
    if (!form.tribunal) errs.tribunal = "Selecione um tribunal";
    setErrors(errs);
    return Object.keys(errs).length === 0;
  }

  function handleSubmit(e) {
    e.preventDefault();
    if (!validate()) return;

    const payload = {
      numero_processo: form.numero_processo,
      cpf_cnpj: form.cpf_cnpj,
      beneficiario: form.beneficiario,
      valor: parseFloat(form.valor),
      tribunal: form.tribunal,
      vara: form.vara || null,
      data_publicacao: form.data_publicacao ? new Date(form.data_publicacao).toISOString() : null,
      observacoes: form.observacoes || null,
    };

    if (isEdit) {
      payload.status = form.status;
    }

    onSubmit(payload);
  }

  const tribunalOptions = tribunais.length
    ? tribunais.map((t) => ({ value: t, label: t }))
    : [{ value: "TRF1", label: "TRF1" }, { value: "TRF3", label: "TRF3" }];

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <Input
        label="Número do Processo"
        id="numero_processo"
        value={form.numero_processo}
        onChange={set("numero_processo")}
        error={errors.numero_processo}
        placeholder="0000000-00.0000.0.00.0000"
        disabled={isEdit}
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Input
          label="CPF/CNPJ"
          id="cpf_cnpj"
          value={form.cpf_cnpj}
          onChange={set("cpf_cnpj")}
          error={errors.cpf_cnpj}
          placeholder="000.000.000-00"
        />
        <Input
          label="Beneficiário"
          id="beneficiario"
          value={form.beneficiario}
          onChange={set("beneficiario")}
          error={errors.beneficiario}
          placeholder="Nome do beneficiário"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Input
          label="Valor (R$)"
          id="valor"
          type="number"
          step="0.01"
          min="0.01"
          value={form.valor}
          onChange={set("valor")}
          error={errors.valor}
          placeholder="0,00"
        />
        <Select
          label="Tribunal"
          id="tribunal"
          value={form.tribunal}
          onChange={set("tribunal")}
          options={tribunalOptions}
          error={errors.tribunal}
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Input
          label="Vara"
          id="vara"
          value={form.vara}
          onChange={set("vara")}
          placeholder="Ex: 1ª Vara Federal"
        />
        <Input
          label="Data de Publicação"
          id="data_publicacao"
          type="date"
          value={form.data_publicacao}
          onChange={set("data_publicacao")}
        />
      </div>

      {isEdit && (
        <Select
          label="Status"
          id="status"
          value={form.status}
          onChange={set("status")}
          options={STATUS_OPTIONS}
        />
      )}

      <div>
        <label htmlFor="observacoes" className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
          Observações
        </label>
        <textarea
          id="observacoes"
          rows={3}
          value={form.observacoes}
          onChange={set("observacoes")}
          className="w-full rounded-lg border border-gray-300 dark:border-gray-600 px-3 py-2 text-sm bg-white dark:bg-gray-800 dark:text-gray-100 focus:outline-none focus:ring-2 focus:ring-primary-500"
          placeholder="Anotações opcionais..."
        />
      </div>

      <div className="flex justify-end gap-3 pt-2">
        <Button type="button" variant="secondary" onClick={onCancel}>
          Cancelar
        </Button>
        <Button type="submit" disabled={loading}>
          <Save size={16} />
          {loading ? "Salvando..." : isEdit ? "Atualizar" : "Cadastrar"}
        </Button>
      </div>
    </form>
  );
}
