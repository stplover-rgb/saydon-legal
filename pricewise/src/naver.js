// 네이버 쇼핑 검색 API 클라이언트.
// 환경변수(NAVER_CLIENT_ID / NAVER_CLIENT_SECRET)가 있으면 실시세를 조회하고,
// 없으면 데모용 목 데이터를 반환한다. (키 없이도 앱을 실행/체험할 수 있게)

const ENDPOINT = "https://openapi.naver.com/v1/search/shop.json";

export function hasCredentials() {
  return Boolean(process.env.NAVER_CLIENT_ID && process.env.NAVER_CLIENT_SECRET);
}

/**
 * 상품명을 검색해 비교용 가격 표본을 가져온다.
 * @param {string} query 상품명/모델명
 * @returns {Promise<{source:string, items: Array, prices:number[]}>}
 */
export async function searchPrices(query) {
  if (!hasCredentials()) {
    return mockSearch(query);
  }

  const url = `${ENDPOINT}?query=${encodeURIComponent(query)}&display=40&sort=asc`;
  const res = await fetch(url, {
    headers: {
      "X-Naver-Client-Id": process.env.NAVER_CLIENT_ID,
      "X-Naver-Client-Secret": process.env.NAVER_CLIENT_SECRET,
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`네이버 API 오류 (${res.status}): ${text.slice(0, 200)}`);
  }
  const data = await res.json();
  const items = (data.items || []).map((it) => ({
    title: it.title.replace(/<[^>]+>/g, ""), // <b> 태그 제거
    price: Number(it.lprice),
    mall: it.mallName,
    link: it.link,
    image: it.image,
  }));
  return {
    source: "naver",
    items,
    prices: items.map((i) => i.price).filter((n) => n > 0),
  };
}

// 키가 없을 때 쓰는 데모 데이터. 검색어 길이로 가짜 기준가를 만들어 분포를 흩뿌린다.
function mockSearch(query) {
  const seed = [...query].reduce((a, c) => a + c.charCodeAt(0), 0) || 1;
  const basePrice = 30000 + (seed % 40) * 5000; // 3만~23만 사이 기준가
  const items = Array.from({ length: 12 }, (_, i) => {
    const jitter = ((seed * (i + 3)) % 35) / 100 - 0.15; // -15% ~ +20%
    const price = Math.max(1000, Math.round((basePrice * (1 + jitter)) / 100) * 100);
    return {
      title: `${query} 관련 상품 ${i + 1}`,
      price,
      mall: ["데모몰A", "데모몰B", "데모몰C"][i % 3],
      link: "#",
      image: "",
    };
  });
  return {
    source: "mock",
    items,
    prices: items.map((i) => i.price),
  };
}
