import assert from "node:assert/strict";
import { test } from "node:test";
import { fitSize, widestPart } from "./fit.ts";

const pixels = (value: string, tile: number) => {
  const [, max, cqw] = fitSize(value, 30).match(/min\((\d+)px, ([\d.]+)cqw\)/)!;
  return Math.min(Number(max), (Number(cqw) / 100) * tile);
};

test("short values keep the full size in a phone tile", () => {
  assert.equal(pixels("35.6", 110), 30);
  assert.equal(pixels("$78.5K", 134), 30);
});

test("a long number shrinks to the width of its tile", () => {
  const size = pixels("30,188,424", 134);
  assert.ok(size < 30 && size > 20);
  assert.ok(size * widestPart("30,188,424") <= 134.1);
});

test("a range is measured by its longer side because it can wrap at the dash", () => {
  assert.equal(widestPart("$1M–$12.5M"), widestPart("$12.5M"));
});
