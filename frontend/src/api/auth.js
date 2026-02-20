import client from "./client";

export async function login(email, password) {
  const params = new URLSearchParams();
  params.append("username", email);
  params.append("password", password);

  const { data } = await client.post("/auth/login", params, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
  return data;
}

export async function register(email, password, fullName) {
  const { data } = await client.post("/auth/register", {
    email,
    password,
    full_name: fullName,
  });
  return data;
}
