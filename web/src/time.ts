export function byNewest(a: string, b: string) {
  const time = (value: string) =>
    Number.isFinite(Date.parse(value)) ? Date.parse(value) : -Infinity;
  return time(b) - time(a);
}
export function newestCreated(
  a: { created_at: string },
  b: { created_at: string },
) {
  return byNewest(a.created_at, b.created_at);
}
export function localTime(value: string, detailed = false) {
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "Time unknown";
  return new Intl.DateTimeFormat(undefined, {
    hourCycle: "h23",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    ...(detailed
      ? ({
          year: "numeric",
          month: "short",
          day: "numeric",
          timeZoneName: "short",
        } as const)
      : {}),
  }).format(date);
}
