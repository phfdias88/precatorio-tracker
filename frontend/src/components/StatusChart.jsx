import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip } from "recharts";
import Card from "./ui/Card";
import { STATUS_COLORS, STATUS_LABELS } from "../utils/constants";
import { formatCurrency } from "../utils/formatters";

export default function StatusChart({ items = [] }) {
  const statusCount = {};
  const statusValor = {};

  items.forEach((p) => {
    statusCount[p.status] = (statusCount[p.status] || 0) + 1;
    statusValor[p.status] = (statusValor[p.status] || 0) + parseFloat(p.valor || 0);
  });

  const chartData = Object.entries(statusCount).map(([status, count]) => ({
    name: STATUS_LABELS[status] || status,
    value: count,
    valor: statusValor[status] || 0,
    color: STATUS_COLORS[status]?.chart || "#6b7280",
  }));

  if (chartData.length === 0) {
    return (
      <Card className="p-6">
        <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-4">
          Distribuição por Status
        </h3>
        <p className="text-sm text-gray-500 dark:text-gray-400 text-center py-8">
          Nenhum precatório cadastrado
        </p>
      </Card>
    );
  }

  return (
    <Card className="p-6">
      <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-4">
        Distribuição por Status
      </h3>
      <ResponsiveContainer width="100%" height={280}>
        <PieChart>
          <Pie
            data={chartData}
            cx="50%"
            cy="50%"
            innerRadius={60}
            outerRadius={100}
            paddingAngle={3}
            dataKey="value"
          >
            {chartData.map((entry, i) => (
              <Cell key={i} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip
            content={({ payload }) => {
              if (!payload?.length) return null;
              const d = payload[0].payload;
              return (
                <div className="rounded-lg border border-gray-200 bg-white dark:border-gray-700 dark:bg-gray-800 p-3 shadow-lg text-sm">
                  <p className="font-medium text-gray-900 dark:text-white">{d.name}</p>
                  <p className="text-gray-500 dark:text-gray-400">{d.value} precatório(s)</p>
                  <p className="text-gray-500 dark:text-gray-400">{formatCurrency(d.valor)}</p>
                </div>
              );
            }}
          />
          <Legend
            formatter={(value) => (
              <span className="text-sm text-gray-600 dark:text-gray-400">{value}</span>
            )}
          />
        </PieChart>
      </ResponsiveContainer>
    </Card>
  );
}
