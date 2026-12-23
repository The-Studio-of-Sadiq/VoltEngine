// Optional API token (H10): when the solver runs with VOLTENGINE_API_TOKEN
// set, attach it to every fetch. Token lives in localStorage only.
const API_TOKEN_KEY = "voltengine-api-token";
const nativeFetch = window.fetch.bind(window);
window.fetch = (input: RequestInfo | URL, init?: RequestInit) => {
  const token = window.localStorage.getItem(API_TOKEN_KEY);
  if (!token) return nativeFetch(input, init);
  const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
  headers.set("X-VoltEngine-Token", token);
  return nativeFetch(input, { ...init, headers });
};
