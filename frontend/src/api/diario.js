import client from "./client";

export async function uploadPdf(file) {
  const formData = new FormData();
  formData.append("arquivo", file);
  const { data } = await client.post("/diario/upload-pdf", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 120000,
  });
  return data;
}

export async function processarTexto(texto, nomeArquivo = "texto_manual") {
  const { data } = await client.post("/diario/processar-texto", {
    texto,
    nome_arquivo: nomeArquivo,
  });
  return data;
}

export async function buscarDiario(dataStr, caderno = "A", forcar = false) {
  const { data } = await client.post(
    "/diario/buscar-diario",
    { data: dataStr, caderno, forcar },
    { timeout: 180000 }
  );
  return data;
}

export async function buscarDJEN(dataStr, forcar = false) {
  const { data } = await client.post(
    "/diario/buscar-djen",
    { data: dataStr, forcar },
    { timeout: 180000 }
  );
  return data;
}

export async function listarDownloads(skip = 0, limit = 20) {
  const { data } = await client.get("/diario/downloads", {
    params: { skip, limit },
  });
  return data;
}

export async function limparDownloads() {
  const { data } = await client.delete("/diario/downloads");
  return data;
}

export async function listarCadernos() {
  const { data } = await client.get("/diario/cadernos");
  return data;
}

export async function relatorioDiario(dataISO) {
  const { data } = await client.get("/diario/relatorio-diario", {
    params: { data: dataISO },
  });
  return data;
}
