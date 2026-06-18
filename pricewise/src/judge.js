// 가격 판단(적정/저렴/비쌈) 핵심 로직 — 순수 함수로 작성해 테스트 가능하게 유지한다.

/** 오름차순 정렬된 배열에서 분위수(0~1) 값을 선형 보간으로 구한다. */
export function quantile(sorted, q) {
  if (sorted.length === 0) return null;
  if (sorted.length === 1) return sorted[0];
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  const next = sorted[base + 1] ?? sorted[base];
  return sorted[base] + rest * (next - sorted[base]);
}

/** 가격 배열의 기초 통계를 계산한다. */
export function stats(prices) {
  const nums = prices
    .map(Number)
    .filter((n) => Number.isFinite(n) && n > 0)
    .sort((a, b) => a - b);
  if (nums.length === 0) return null;
  const sum = nums.reduce((a, b) => a + b, 0);
  return {
    count: nums.length,
    min: nums[0],
    max: nums[nums.length - 1],
    avg: Math.round(sum / nums.length),
    median: Math.round(quantile(nums, 0.5)),
    p25: Math.round(quantile(nums, 0.25)),
    p75: Math.round(quantile(nums, 0.75)),
  };
}

// 중고 시세를 신품 중앙값으로부터 추정할 때 쓰는 기본 감가 범위(상한/하한 비율).
// 카테고리별로 조정 가능하나 MVP에서는 단일 기본값을 쓴다.
const USED_RATIO = { low: 0.55, high: 0.8 };

/**
 * 목표 가격이 시세 분포에서 어디에 위치하는지 판정한다.
 * @param {number} targetPrice 사용자가 사려는(또는 보고 있는) 가격
 * @param {number[]} comps 비교할 시세 표본 (신품 기준 가격들)
 * @param {'new'|'used'} condition 상품 상태
 * @returns {object} 판정 결과
 */
export function judge(targetPrice, comps, condition = "new") {
  const target = Number(targetPrice);
  if (!Number.isFinite(target) || target <= 0) {
    return { ok: false, error: "유효한 가격을 입력해주세요." };
  }
  const base = stats(comps);
  if (!base) {
    return { ok: false, error: "비교할 시세 데이터가 없습니다." };
  }

  // 중고라면 신품 시세를 감가해 기대 시세 구간을 만든다.
  const reference =
    condition === "used"
      ? {
          ...base,
          low: Math.round(base.median * USED_RATIO.low),
          fairLow: Math.round(base.median * USED_RATIO.low),
          fairHigh: Math.round(base.median * USED_RATIO.high),
          median: Math.round(base.median * ((USED_RATIO.low + USED_RATIO.high) / 2)),
        }
      : {
          ...base,
          fairLow: base.p25,
          fairHigh: base.p75,
        };

  const { fairLow, fairHigh, median } = reference;

  let verdict, level;
  if (target < fairLow * 0.85) {
    verdict = "매우 저렴";
    level = "great";
  } else if (target <= fairLow) {
    verdict = "저렴";
    level = "good";
  } else if (target <= fairHigh) {
    verdict = "적정";
    level = "fair";
  } else if (target <= fairHigh * 1.2) {
    verdict = "다소 비쌈";
    level = "high";
  } else {
    verdict = "비쌈";
    level = "bad";
  }

  const diffVsMedian = Math.round(((target - median) / median) * 100);

  return {
    ok: true,
    verdict,
    level,
    target,
    condition,
    diffVsMedian, // 중앙값 대비 % (음수면 더 쌈)
    fairRange: { low: fairLow, high: fairHigh },
    stats: base,
    reason: buildReason({ verdict, target, median, fairLow, fairHigh, diffVsMedian, condition, count: base.count }),
  };
}

function won(n) {
  return n.toLocaleString("ko-KR") + "원";
}

function buildReason({ verdict, target, median, fairLow, fairHigh, diffVsMedian, condition, count }) {
  const kind = condition === "used" ? "신품 시세 기준 적정 중고가" : "시세";
  const cmp =
    diffVsMedian < 0
      ? `중앙값보다 약 ${Math.abs(diffVsMedian)}% 저렴`
      : diffVsMedian > 0
        ? `중앙값보다 약 ${diffVsMedian}% 비쌈`
        : "중앙값과 비슷";
  return (
    `표본 ${count}건의 ${kind} 적정 구간은 ${won(fairLow)}~${won(fairHigh)} 입니다. ` +
    `입력하신 ${won(target)}은(는) ${cmp}하여 '${verdict}'으로 판단됩니다.`
  );
}
