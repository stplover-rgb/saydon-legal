// 가격 조언 웹앱 서버 — Node 내장 모듈만 사용(외부 의존성 없음).
// 정적 파일(public/) 제공 + 가격 판정 API(/api/advise)를 노출한다.
import http from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { searchPrices, hasCredentials } from "./src/naver.js";
import { judge } from "./src/judge.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = path.join(__dirname, "public");
const PORT = process.env.PORT || 3000;

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
};

function sendJson(res, status, body) {
  const data = JSON.stringify(body);
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8" });
  res.end(data);
}

async function readBody(req) {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  if (chunks.length === 0) return {};
  try {
    return JSON.parse(Buffer.concat(chunks).toString("utf-8"));
  } catch {
    return null;
  }
}

async function handleAdvise(req, res) {
  const body = await readBody(req);
  if (!body) return sendJson(res, 400, { ok: false, error: "잘못된 요청 형식입니다." });

  const { query, price, condition = "new" } = body;
  if (!query || !String(query).trim()) {
    return sendJson(res, 400, { ok: false, error: "상품명을 입력해주세요." });
  }
  if (!price) {
    return sendJson(res, 400, { ok: false, error: "비교할 가격을 입력해주세요." });
  }

  try {
    const market = await searchPrices(String(query).trim());
    if (market.prices.length === 0) {
      return sendJson(res, 200, {
        ok: false,
        error: "해당 상품의 시세 데이터를 찾지 못했습니다. 상품명을 더 구체적으로 입력해보세요.",
      });
    }
    const result = judge(Number(price), market.prices, condition);
    return sendJson(res, 200, {
      ...result,
      source: market.source,
      samples: market.items.slice(0, 8),
    });
  } catch (err) {
    return sendJson(res, 502, { ok: false, error: `시세 조회 실패: ${err.message}` });
  }
}

async function serveStatic(req, res) {
  let urlPath = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (urlPath === "/") urlPath = "/index.html";
  // 디렉터리 탈출 방지
  const filePath = path.join(PUBLIC_DIR, path.normalize(urlPath).replace(/^(\.\.[/\\])+/, ""));
  if (!filePath.startsWith(PUBLIC_DIR)) {
    res.writeHead(403);
    return res.end("Forbidden");
  }
  try {
    const content = await readFile(filePath);
    const ext = path.extname(filePath);
    res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
    res.end(content);
  } catch {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not Found");
  }
}

const server = http.createServer(async (req, res) => {
  if (req.method === "POST" && req.url === "/api/advise") return handleAdvise(req, res);
  if (req.method === "GET" && req.url === "/api/health") {
    return sendJson(res, 200, { ok: true, mode: hasCredentials() ? "naver" : "demo" });
  }
  if (req.method === "GET") return serveStatic(req, res);
  res.writeHead(405);
  res.end("Method Not Allowed");
});

server.listen(PORT, () => {
  const mode = hasCredentials() ? "네이버 실시세" : "데모(목 데이터)";
  console.log(`PriceWise 서버 실행 중: http://localhost:${PORT}  [모드: ${mode}]`);
});
