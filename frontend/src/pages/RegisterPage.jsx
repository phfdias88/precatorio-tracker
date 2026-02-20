import { useState } from "react";
import { Link, useNavigate } from "react-router";
import { useAuth } from "../hooks/useAuth";
import Button from "../components/ui/Button";
import Input from "../components/ui/Input";
import { UserPlus } from "lucide-react";

export default function RegisterPage() {
  const { register, loading } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ fullName: "", email: "", password: "", confirm: "" });
  const [error, setError] = useState("");

  function set(field) {
    return (e) => setForm((prev) => ({ ...prev, [field]: e.target.value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (form.password !== form.confirm) {
      setError("As senhas não coincidem");
      return;
    }

    try {
      await register(form.email, form.password, form.fullName);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || "Erro ao cadastrar");
    }
  }

  return (
    <>
      <h2 className="text-xl font-bold text-gray-900 dark:text-white mb-6">Criar conta</h2>

      {error && (
        <div className="mb-4 rounded-lg bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 p-3 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Nome completo"
          id="fullName"
          required
          minLength={2}
          value={form.fullName}
          onChange={set("fullName")}
          placeholder="Seu nome"
        />
        <Input
          label="E-mail"
          id="email"
          type="email"
          required
          value={form.email}
          onChange={set("email")}
          placeholder="seu@email.com"
        />
        <Input
          label="Senha"
          id="password"
          type="password"
          required
          minLength={8}
          value={form.password}
          onChange={set("password")}
          placeholder="Mínimo 8 caracteres"
        />
        <Input
          label="Confirmar senha"
          id="confirm"
          type="password"
          required
          minLength={8}
          value={form.confirm}
          onChange={set("confirm")}
          placeholder="Repita a senha"
        />
        <Button type="submit" disabled={loading} className="w-full">
          <UserPlus size={18} />
          {loading ? "Cadastrando..." : "Cadastrar"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-gray-500 dark:text-gray-400">
        Já tem conta?{" "}
        <Link to="/login" className="font-medium text-primary-600 hover:text-primary-500">
          Entrar
        </Link>
      </p>
    </>
  );
}
