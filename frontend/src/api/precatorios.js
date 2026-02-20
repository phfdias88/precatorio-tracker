import client from "./client";

export async function getTribunais() {
  const { data } = await client.get("/precatorios/tribunais");
  return data;
}

export async function buscar(termo, tribunal) {
  const { data } = await client.post("/precatorios/buscar", { termo, tribunal });
  return data;
}

export async function list(skip = 0, limit = 50) {
  const { data } = await client.get("/precatorios/", { params: { skip, limit } });
  return data;
}

export async function getById(id) {
  const { data } = await client.get(`/precatorios/${id}`);
  return data;
}

export async function create(payload) {
  const { data } = await client.post("/precatorios/", payload);
  return data;
}

export async function update(id, payload) {
  const { data } = await client.patch(`/precatorios/${id}`, payload);
  return data;
}

export async function remove(id) {
  await client.delete(`/precatorios/${id}`);
}
