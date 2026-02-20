import { Link } from "react-router";
import { Home } from "lucide-react";
import Button from "../components/ui/Button";

export default function NotFoundPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-950 px-4">
      <div className="text-center">
        <p className="text-7xl font-bold text-primary-600">404</p>
        <h1 className="mt-4 text-2xl font-bold text-gray-900 dark:text-white">
          Página não encontrada
        </h1>
        <p className="mt-2 text-gray-500 dark:text-gray-400">
          A página que você está procurando não existe ou foi removida.
        </p>
        <div className="mt-6">
          <Link to="/">
            <Button>
              <Home size={18} />
              Voltar ao início
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
