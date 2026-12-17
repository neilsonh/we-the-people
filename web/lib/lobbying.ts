export type Quarter = { year: number; q: number; reports: number; amount: number };

export function quarterLabel(year: number, q: number) {
  return `Q${q} ${year}`;
}

export function completeQuarters(quarters: Quarter[]) {
  const most = Math.max(0, ...quarters.map((x) => x.reports));
  return quarters.filter((x) => x.reports >= most * 0.6);
}

export function clientHref(name: string) {
  return `/lobbying/clients/${encodeURIComponent(name)}`;
}

export function firmHref(id: string | number) {
  return `/lobbying/firms/${id}`;
}
