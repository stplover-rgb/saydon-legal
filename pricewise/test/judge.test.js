import { test } from "node:test";
import assert from "node:assert/strict";
import { stats, quantile, judge } from "../src/judge.js";

test("quantile 선형 보간", () => {
  const s = [10, 20, 30, 40];
  assert.equal(quantile(s, 0), 10);
  assert.equal(quantile(s, 1), 40);
  assert.equal(quantile(s, 0.5), 25);
});

test("stats 는 0/음수/비숫자를 거른다", () => {
  const r = stats([100, 0, -5, "200", 300, NaN]);
  assert.equal(r.count, 3);
  assert.equal(r.min, 100);
  assert.equal(r.max, 300);
});

test("stats 빈 입력은 null", () => {
  assert.equal(stats([]), null);
});

const comps = [80000, 85000, 90000, 95000, 100000, 110000]; // p25≈86250, p75≈98750

test("적정 구간(p25~p75) 안의 가격은 '적정'", () => {
  const r = judge(92000, comps, "new");
  assert.equal(r.ok, true);
  assert.equal(r.verdict, "적정");
  assert.equal(r.level, "fair");
});

test("p25 이하 가격은 '저렴' 또는 '매우 저렴'", () => {
  const r = judge(84000, comps, "new");
  assert.ok(["저렴", "매우 저렴"].includes(r.verdict));
});

test("아주 낮은 가격은 '매우 저렴'", () => {
  const r = judge(50000, comps, "new");
  assert.equal(r.verdict, "매우 저렴");
  assert.equal(r.level, "great");
});

test("p75 초과 가격은 비쌈 계열", () => {
  const r = judge(130000, comps, "new");
  assert.ok(["다소 비쌈", "비쌈"].includes(r.verdict));
});

test("중고는 신품 시세를 감가해 더 낮은 적정 구간을 만든다", () => {
  const used = judge(60000, comps, "used");
  assert.equal(used.ok, true);
  // 적정 중고 상한이 신품 중앙값(약 92500)보다 낮아야 한다
  assert.ok(used.fairRange.high < 92500);
});

test("유효하지 않은 가격은 에러", () => {
  assert.equal(judge(0, comps).ok, false);
  assert.equal(judge(-1, comps).ok, false);
  assert.equal(judge("abc", comps).ok, false);
});

test("표본 없으면 에러", () => {
  assert.equal(judge(1000, []).ok, false);
});

test("diffVsMedian 부호 (싸면 음수)", () => {
  const r = judge(80000, comps, "new");
  assert.ok(r.diffVsMedian < 0);
});
