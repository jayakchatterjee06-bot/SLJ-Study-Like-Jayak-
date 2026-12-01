// Thin fetch wrapper. Errors are classified so screens can show the right calm message.
export class ApiError extends Error {
  constructor(kind, message) {
    super(message);
    this.kind = kind; // "offline" | "network" | "server"
  }
}

export async function api(path, body) {
  if (!navigator.onLine) throw new ApiError("offline", "You are offline.");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch(path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    if (!response.ok) throw new ApiError("server", `Request failed (${response.status}).`);
    return await response.json();
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError("network", "Could not reach the server.");
  } finally {
    clearTimeout(timer);
  }
}
