export const REQUEST_TIMEOUT_MS = 75_000;

export function timedController() {
  const controller = new AbortController();
  const timer = setTimeout(
    () =>
      controller.abort(
        new DOMException("数据服务等待超过75秒，请手动重试", "TimeoutError"),
      ),
    REQUEST_TIMEOUT_MS,
  );
  return { controller, finish: () => clearTimeout(timer) };
}
