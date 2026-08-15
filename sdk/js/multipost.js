// SDK JS mínimo — um agente publica em uma linha.
//   import { MultiPost } from "./multipost.js";
//   await new MultiPost("http://localhost:8000", apiKey).publish({
//     agent: "Claude", brand: "Aparência Fina", objective: "Instagram", content: "..." });

export class MultiPost {
  constructor(baseUrl, apiKey = null) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.headers = { "content-type": "application/json" };
    if (apiKey) this.headers["x-api-key"] = apiKey;
  }

  async publish({ agent, content, brand = null, objective = null, ...extra }) {
    const res = await fetch(`${this.baseUrl}/v1/ingest`, {
      method: "POST",
      headers: this.headers,
      body: JSON.stringify({ agent, content, brand, objective, extra }),
    });
    if (!res.ok) throw new Error(`ingest falhou: ${res.status}`);
    return res.json();
  }
}
