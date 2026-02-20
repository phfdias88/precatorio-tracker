import { useEffect } from "react";
import { Link } from "react-router";
import { ArrowRight } from "lucide-react";
import KpiCards from "../components/KpiCards";
import StatusChart from "../components/StatusChart";
import PrecatorioTable from "../components/PrecatorioTable";
import Card from "../components/ui/Card";
import Spinner from "../components/ui/Spinner";
import { usePrecatorios } from "../hooks/usePrecatorios";

export default function DashboardPage() {
  const { items, total, loading, fetch } = usePrecatorios();

  useEffect(() => {
    fetch(0, 100);
  }, [fetch]);

  if (loading && items.length === 0) {
    return (
      <div className="flex justify-center py-20">
        <Spinner size={36} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <KpiCards items={items} total={total} />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <StatusChart items={items} />

        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-gray-700 dark:text-gray-300">
              Últimos Precatórios
            </h3>
            <Link
              to="/precatorios"
              className="inline-flex items-center gap-1 text-xs font-medium text-primary-600 hover:text-primary-500"
            >
              Ver todos <ArrowRight size={14} />
            </Link>
          </div>
          <PrecatorioTable
            items={items.slice(0, 5)}
            total={total}
            loading={loading}
            compact
          />
        </Card>
      </div>
    </div>
  );
}
