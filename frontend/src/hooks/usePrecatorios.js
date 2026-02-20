import { useState, useCallback } from "react";
import * as api from "../api/precatorios";

export function usePrecatorios() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const fetch = useCallback(async (skip = 0, limit = 50) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.list(skip, limit);
      setItems(data.items || []);
      setTotal(data.total || 0);
    } catch (err) {
      setError(err.response?.data?.detail || "Erro ao carregar precatórios");
    } finally {
      setLoading(false);
    }
  }, []);

  return { items, total, loading, error, fetch };
}
