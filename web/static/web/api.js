// Talks to the REST API and keeps the user signed in.

const STORE = "debate007.tokens";
const OFFLINE = "Can't reach the server. Check that it is running, then try again.";

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.error?.message || "Something went wrong. Try again.");
    this.status = status;
    this.code = body?.error?.code || "";
    this.details = body?.error?.details || {};
  }
}

function readTokens() {
  try {
    return JSON.parse(localStorage.getItem(STORE));
  } catch {
    return null;
  }
}

export const isSignedIn = () => Boolean(readTokens()?.refresh);

function saveTokens(tokens) {
  if (tokens) localStorage.setItem(STORE, JSON.stringify(tokens));
  else localStorage.removeItem(STORE);
}

async function send(method, path, body, access) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (access) headers.Authorization = `Bearer ${access}`;
  try {
    return await fetch(`/api/v1${path}`, { method, headers, body: body && JSON.stringify(body) });
  } catch {
    throw new ApiError(0, { error: { message: OFFLINE } });
  }
}

async function parse(response) {
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, body);
  return body;
}

// A refresh token works once, so only one browser tab may use it at a time.
function oneTabAtATime(work) {
  return navigator.locks ? navigator.locks.request(STORE, work) : work();
}

function renew(expired) {
  return oneTabAtATime(async () => {
    const tokens = readTokens();
    if (!tokens) return null;
    if (tokens.access !== expired) return tokens; // Another tab has already renewed it.
    const response = await send("POST", "/auth/refresh/", { refresh: tokens.refresh });
    if (response.status === 401) {
      saveTokens(null);
      return null;
    }
    const fresh = await parse(response);
    saveTokens(fresh);
    return fresh;
  });
}

async function request(method, path, body) {
  let tokens = readTokens();
  let response = await send(method, path, body, tokens?.access);
  if (response.status === 401 && tokens) {
    tokens = await renew(tokens.access);
    if (tokens) response = await send(method, path, body, tokens.access);
  }
  if (response.status === 401) {
    saveTokens(null);
    window.dispatchEvent(new Event("signedout"));
  }
  return parse(response);
}

export const get = (path) => request("GET", path);
export const post = (path, body) => request("POST", path, body);
export const remove = (path) => request("DELETE", path);

export async function signIn(email, password) {
  saveTokens(await parse(await send("POST", "/auth/login/", { email, password })));
}

export async function register(name, email, password) {
  await parse(await send("POST", "/auth/register/", { name, email, password }));
  await signIn(email, password);
}

export async function signOut() {
  const tokens = readTokens();
  try {
    if (tokens) await post("/auth/logout/", { refresh: tokens.refresh });
  } catch {
    // The user still wants to leave this browser, even if the server is away.
  }
  saveTokens(null);
}
