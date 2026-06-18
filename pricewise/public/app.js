const form = document.getElementById("form");
const result = document.getElementById("result");
const submitBtn = document.getElementById("submit");
const modeBadge = document.getElementById("mode");

const won = (n) => Number(n).toLocaleString("ko-KR") + "원";

// 실행 모드(데모/실시세) 표시
fetch("/api/health")
  .then((r) => r.json())
  .then((d) => {
    modeBadge.hidden = false;
    modeBadge.textContent = d.mode === "naver" ? "네이버 실시세 연동" : "데모 모드 (시세 예시)";
  })
  .catch(() => {});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const query = document.getElementById("query").value.trim();
  const price = Number(document.getElementById("price").value);
  const condition = document.querySelector('input[name="condition"]:checked').value;

  submitBtn.disabled = true;
  submitBtn.textContent = "시세 분석 중…";

  try {
    const res = await fetch("/api/advise", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, price, condition }),
    });
    const data = await res.json();
    renderResult(data);
  } catch (err) {
    renderError("네트워크 오류가 발생했어요. 다시 시도해주세요.");
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "시세로 판단하기";
  }
});

function renderError(msg) {
  result.hidden = false;
  result.innerHTML = `<p class="error">${msg}</p>`;
}

function renderResult(d) {
  if (!d.ok) return renderError(d.error || "분석에 실패했어요.");

  const { verdict, level, diffVsMedian, fairRange, stats, reason, samples, target, condition } = d;

  // 게이지: 적정구간 하한~상한을 기준으로 target 위치를 0~100%로 환산
  const lo = fairRange.low * 0.7;
  const hi = fairRange.high * 1.3;
  const pos = Math.max(2, Math.min(98, ((target - lo) / (hi - lo)) * 100));

  const diffText =
    diffVsMedian < 0
      ? `시세 중앙값보다 ${Math.abs(diffVsMedian)}% 저렴`
      : diffVsMedian > 0
        ? `시세 중앙값보다 ${diffVsMedian}% 비쌈`
        : "시세 중앙값과 동일";

  const sampleRows = (samples || [])
    .map(
      (s) =>
        `<div class="sample"><span class="t">${escapeHtml(s.title)}</span><span class="p">${won(s.price)}</span></div>`,
    )
    .join("");

  result.hidden = false;
  result.innerHTML = `
    <div class="verdict">
      <span class="badge lv-${level}">${verdict}</span>
      <span class="diff">${diffText}</span>
    </div>
    <p class="reason">${escapeHtml(reason)}</p>

    <div class="gauge">
      <div class="gauge-track"><div class="gauge-mark" style="left:${pos}%"></div></div>
      <div class="gauge-labels"><span>저렴</span><span>적정</span><span>비쌈</span></div>
    </div>

    <div class="stats">
      <div class="stat"><div class="k">최저가</div><div class="v">${won(stats.min)}</div></div>
      <div class="stat"><div class="k">${condition === "used" ? "적정 중고가" : "중앙값"}</div><div class="v">${won(Math.round((fairRange.low + fairRange.high) / 2))}</div></div>
      <div class="stat"><div class="k">최고가</div><div class="v">${won(stats.max)}</div></div>
    </div>

    ${
      sampleRows
        ? `<div class="samples"><h3>참고 시세 (표본 ${stats.count}건 중)</h3>${sampleRows}</div>`
        : ""
    }
  `;
  result.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
