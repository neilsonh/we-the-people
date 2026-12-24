const NARROW = /[.,\s]/;

export function widestPart(value: string) {
  const widths = value.split(/(?<=[\s–])/).map((part) => [...part.trim()].reduce((sum, c) => sum + (NARROW.test(c) ? 0.3 : c === "%" ? 0.9 : 0.66), 0));
  return Math.max(...widths, 1);
}

export function fitSize(value: string, max: number) {
  return `min(${max}px, ${(100 / widestPart(value)).toFixed(2)}cqw)`;
}
