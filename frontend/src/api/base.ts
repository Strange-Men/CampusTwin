const loopbackHosts = new Set(["localhost", "127.0.0.1", "[::1]"]);

export function normalizeApiBase(raw: string, allowLoopback = false): string {
  if (!raw.trim()) return "";
  let url: URL;
  try {
    url = new URL(raw.trim());
  } catch {
    throw new Error("API地址必须是HTTPS服务来源，不能含凭证、路径或查询参数");
  }
  if (
    (url.protocol !== "https:" &&
      !(
        allowLoopback &&
        loopbackHosts.has(url.hostname) &&
        url.protocol === "http:"
      )) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    (url.pathname !== "/" && url.pathname !== "")
  )
    throw new Error("API地址必须是HTTPS服务来源，不能含凭证、路径或查询参数");
  return url.origin;
}

export function apiUrl(path: string): string {
  if (!path.startsWith("/") || path.startsWith("//"))
    throw new Error("API路径必须以单个斜杠开头");
  const localPage =
    typeof location !== "undefined" &&
    loopbackHosts.has(location.hostname) &&
    location.protocol === "http:";
  return (
    normalizeApiBase(import.meta.env.VITE_API_BASE_URL || "", localPage) +
    "/api/v1" +
    path
  );
}
