import { FileText, DollarSign, Clock, CheckCircle, AlertCircle } from "lucide-react";
import Card from "./ui/Card";
import { formatCurrency } from "../utils/formatters";

export default function KpiCards({ items = [], total = 0 }) {
  const valorTotal = items.reduce((sum, p) => sum + parseFloat(p.valor || 0), 0);
  const pendentes = items.filter((p) => p.status === "PENDENTE").length;
  const aprovados = items.filter((p) => p.status === "APROVADO").length;
  const pagos = items.filter((p) => p.status === "PAGO").length;

  const cards = [
    {
      label: "Total de Precatórios",
      value: total,
      icon: FileText,
      color: "text-primary-600 bg-primary-100 dark:bg-primary-900/30",
    },
    {
      label: "Valor Total",
      value: formatCurrency(valorTotal),
      icon: DollarSign,
      color: "text-emerald-600 bg-emerald-100 dark:bg-emerald-900/30",
    },
    {
      label: "Pendentes",
      value: pendentes,
      icon: Clock,
      color: "text-yellow-600 bg-yellow-100 dark:bg-yellow-900/30",
    },
    {
      label: "Aprovados",
      value: aprovados,
      icon: CheckCircle,
      color: "text-green-600 bg-green-100 dark:bg-green-900/30",
    },
    {
      label: "Pagos",
      value: pagos,
      icon: AlertCircle,
      color: "text-emerald-700 bg-emerald-100 dark:bg-emerald-900/30",
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
      {cards.map(({ label, value, icon: Icon, color }) => (
        <Card key={label} className="p-4">
          <div className="flex items-center gap-3">
            <div className={`p-2.5 rounded-lg ${color}`}>
              <Icon size={20} />
            </div>
            <div>
              <p className="text-xs font-medium text-gray-500 dark:text-gray-400">{label}</p>
              <p className="text-xl font-bold text-gray-900 dark:text-white">{value}</p>
            </div>
          </div>
        </Card>
      ))}
    </div>
  );
}
