/** 품질 진단용 캡처. 앱 코드는 건드리지 않고 임시 DB 로 띄워 페르소나 3명의 경로를 그대로 따라감.
 *  실행: node docs/audit/capture.mjs before   (개선 뒤에는 after)
 *  결과: docs/audit/<이름>/*.png, report.json (화면별 시간, 오류, 작은 글자, 누르기 작은 버튼, 이상한 숫자, 본문) */
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url)), ROOT = path.resolve(HERE, "../.."), WEB = path.join(ROOT, "web"), BACK = path.join(ROOT, "backend");
const { chromium } = createRequire(path.join(WEB, "package.json"))("playwright-core");
const OUT = path.join(HERE, process.argv[2] ?? "before");
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
const API = 8012, PORT = 5182, B = `http://localhost:${PORT}`, win = process.platform === "win32";
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "laughtale-audit-"));
const env = { ...process.env, PYTHONUTF8: "1", LT_ENV: "dev", LT_ENFORCE_PLANS: "false", LT_ALLOW_SIGNUP: "true", LT_SMTP_HOST: "",
  LT_DATABASE_URL: `sqlite:///${tmp.replaceAll("\\", "/")}/audit.db`, LT_PUBLIC_URL: B, LT_API_URL: `http://localhost:${API}` };
const start = (cmd, args, cwd, log) => { const fd = fs.openSync(path.join(tmp, log), "w"); return spawn(cmd, args, { cwd, env, stdio: ["ignore", fd, fd] }); };
const vite = ["node_modules/vite/bin/vite.js"];
const built = spawnSync(process.execPath, [...vite, "build", "--outDir", path.join(tmp, "dist")], { cwd: WEB, env, encoding: "utf8" });
if (built.status !== 0) { console.error(built.stdout, built.stderr); process.exit(1); }
const procs = [
  start(path.join(BACK, ".venv", win ? "Scripts/python.exe" : "bin/python"), ["-m", "uvicorn", "laughtale.api.main:app", "--port", String(API)], BACK, "api.log"),
  start(process.execPath, [...vite, "preview", "--outDir", path.join(tmp, "dist"), "--port", String(PORT), "--strictPort"], WEB, "web.log"),
];
const stop = () => procs.forEach((p) => (win ? spawnSync("taskkill", ["/pid", String(p.pid), "/t", "/f"], { stdio: "ignore" }) : p.kill()));

const report = { shots: [], journey: [], problems: [] };
const DESK = { width: 1440, height: 900 }, PHONE = { width: 390, height: 844 };
let br;

async function person(tag) {
  const ctx = await br.newContext({ viewport: DESK, locale: "ko-KR", timezoneId: "Asia/Seoul" });
  const p = await ctx.newPage(); p.setDefaultTimeout(25000);
  let calls = [];
  p.on("pageerror", (e) => report.problems.push(`${tag} 화면 오류 ${p.url()} ${e.message}`));
  p.on("console", (m) => { if (m.type() === "error") report.problems.push(`${tag} 콘솔 ${p.url()} ${m.text().slice(0, 200)}`); });
  p.on("requestfinished", (q) => { if (q.url().includes("/api/")) calls.push({ u: q.url().replace(B, ""), ms: Math.round(q.timing().responseEnd) }); });
  p.on("response", (r) => { if (r.status() >= 400 && r.url().includes("/api/")) report.problems.push(`${tag} 실패 호출 ${r.status()} ${r.url().replace(B, "")}`); });
  const shot = async (name, vp = "pc") => {
    const m = await p.evaluate(() => {
      const vis = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== "hidden"; };
      const main = document.querySelector("main") ?? document.body, text = main.innerText;
      const small = new Set(), tap = new Set();
      for (const e of document.querySelectorAll("body *")) {
        if (!vis(e) || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
        if (parseFloat(getComputedStyle(e).fontSize) < 12) small.add(`${e.textContent.trim().slice(0, 14)} ${getComputedStyle(e).fontSize}`);
      }
      for (const e of document.querySelectorAll("button, a, input:not([type=range]), select, summary")) {
        const r = e.getBoundingClientRect(); if (vis(e) && r.height < 32) tap.add(`${(e.textContent || e.getAttribute("placeholder") || e.type || "").trim().slice(0, 18)} ${Math.round(r.height)}px`);
      }
      return { over: document.documentElement.scrollWidth - innerWidth, height: document.documentElement.scrollHeight, small: [...small].slice(0, 12), tapCount: tap.size, tap: [...tap].slice(0, 12),
        odd: text.match(/NaN|undefined|Infinity|\[object|-0\.0%|null/g) ?? [], text: text.replace(/\n+/g, " | ").slice(0, 6000) };
    });
    await p.screenshot({ path: path.join(OUT, `${tag}_${name}_${vp}.png`), fullPage: true });
    return m;
  };
  /** 화면 하나를 PC, 휴대폰 폭으로. first 는 처음 열 때, again 은 다시 열 때 걸린 시간 */
  const see = async (url, name, ready) => {
    const open = async () => {
      const t = Date.now(); await p.goto(B + url);
      await p.waitForFunction(() => !document.querySelector(".skel, .skel-page"), null, { timeout: 90000 }).catch(() => report.problems.push(`${tag} 90초 넘게 불러오는 중 ${url}`));
      if (ready) await p.waitForSelector(ready, { timeout: 60000 }).catch(() => report.problems.push(`${tag} ${url} 에서 ${ready} 안 나옴`));
      const ms = Date.now() - t; await p.waitForLoadState("networkidle", { timeout: 60000 }).catch(() => {}); return [ms, Date.now() - t];
    };
    await p.setViewportSize(DESK); calls = []; const [first, all] = await open(); const slow = calls.filter((c) => c.ms > 1500);
    const pc = await shot(name); const [again] = await open();
    await p.setViewportSize(PHONE); await open(); await p.waitForTimeout(600); const phone = await shot(name, "mobile"); await p.setViewportSize(DESK);
    report.shots.push({ tag, url, name, first, all, again, slow, pc, phone: { ...phone, text: undefined } }); console.log(tag, url, `처음 ${first}ms 다시 ${again}ms`);
  };
  const note = (s) => { report.journey.push(`${tag}: ${s}`); console.log(`  ${tag}: ${s}`); };
  const step = async (name, fn) => { try { await fn(); } catch (e) { report.problems.push(`${tag} 막힘 ${name}: ${String(e.message).split("\n")[0]}`); await shot(`stuck_${report.problems.length}`).catch(() => {}); } };
  const call = async (u, data, method = "post") => { const r = await p.request[method](`${B}/api${u}`, data ? { data } : undefined); if (!r.ok()) throw new Error(`${u} ${r.status()} ${await r.text()}`); return r.json(); };
  const signup = async (id) => {
    await p.goto(`${B}/signup`); const i = p.locator("form.login-card input");
    for (const [n, v] of [[0, id], [1, "password123"], [2, "password123"], [3, `${id}@example.com`]]) await i.nth(n).fill(v);
    await i.nth(4).check(); await p.click("form button"); await p.waitForSelector(".shell");
  };
  return { p, see, shot, note, step, call, signup, close: () => ctx.close() };
}

async function run() {
  for (let i = 0; ; i++) {
    if (await Promise.all([fetch(`http://localhost:${API}/api/health`), fetch(B)]).then((r) => r.every((x) => x.ok), () => false)) break;
    if (i > 80) throw new Error("서버가 뜨지 않음"); await new Promise((r) => setTimeout(r, 500));
  }
  br = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? "msedge", headless: true });

  // ---- C: 데이터 없는 신규 가입자. 로그인 전 화면도 여기서 ----
  const c = await person("C");
  for (const [u, n, r] of [["/intro", "01_intro", ".sim-out"], ["/try", "02_try", ".sim-out"], ["/learn", "03_learn"], ["/signup", "04_signup"], ["/login", "05_login"], ["/forgot", "06_forgot"], ["/terms", "07_terms"], ["/privacy", "08_privacy"]]) await c.step(u, () => c.see(u, n, r));
  await c.signup("personac"); await c.p.waitForTimeout(1500); c.note(`가입 직후 화면 ${c.p.url().replace(B, "")}: ${(await c.p.locator("main").innerText()).replace(/\n+/g, " | ").slice(0, 400)}`);
  for (const [u, n] of [["/", "10_home"], ["/plan", "11_plan"], ["/portfolio", "12_portfolio"], ["/tax", "13_tax"], ["/records", "14_records"], ["/watch", "15_watch"], ["/market", "16_market"], ["/valuation", "17_valuation"], ["/account", "18_account"], ["/forecast", "19_forecast"], ["/leaders", "20_leaders"], ["/nopage", "21_notfound"]]) await c.step(u, () => c.see(u, n));
  await c.close();

  // ---- A: 1년차, 실수령 280만원. 세전 연봉은 약 3,900만원으로 넣어 봄 (앱은 세전만 물음) ----
  const a = await person("A"), ap = a.p;
  await a.signup("personaa");
  await a.step("계획", async () => {
    await ap.goto(`${B}/`); await ap.click("main >> text=적립 계획"); await ap.waitForURL(/plan/); await ap.waitForSelector(".calc-big");
    a.note(`계획 화면 처음 값: 연봉 ${await ap.locator(".calc-salary input").first().inputValue()}, 환급 ${await ap.textContent(".calc-big")}`);
    await ap.locator(".calc-salary input").first().fill("2800000"); await ap.waitForTimeout(900); a.note(`연봉 칸에 월 실수령 280만원을 잘못 넣으면: ${await ap.textContent(".calc-big")}, 안내 ${JSON.stringify(await ap.locator(".calc-note").allTextContents())}`); await a.shot("30_wrong_salary");
    await ap.locator(".calc-salary input").first().fill("39000000"); await ap.click(".calc-fill >> text=월 50만원"); await ap.waitForTimeout(900); a.note(`연봉 3,900만원, 월 50만원: ${(await ap.locator(".calc-out").innerText()).replace(/\n+/g, " | ")}`);
    await ap.click("text=이 계획으로 저장"); await ap.waitForSelector(".month"); await a.shot("31_plan_saved");
  });
  await a.step("계좌 없음에서 납입 기록", async () => {
    await ap.goto(`${B}/portfolio`); const kinds = ["pension_savings", "isa"]; let clicks = 0;
    for (const [n, t] of [["연금저축", kinds[0]], ["ISA", kinds[1]]]) { await ap.fill("input[placeholder^='계좌 이름']", n); await ap.locator("form.toolbar select").nth(1).selectOption(t); await ap.click("text=계좌 추가"); await ap.waitForSelector(`td:text-is('${n}')`); clicks += 4; }
    a.note(`거래 종류: ${(await ap.locator("main").innerText()).includes("입금") ? "입금 글자 있음" : "입금 글자 없음"}`);
    await a.shot("32_accounts");
    await ap.locator(".asset-search-box input").first().fill("S&P500"); await ap.locator(".asb-item").first().waitFor({ timeout: 30000 }); await a.shot("33_search"); a.note(`S&P500 검색 결과: ${(await ap.locator(".asb-item").allInnerTexts()).slice(0, 8).join(" / ").replace(/\n/g, " ")}`);
    await ap.locator(".asset-search-box input").first().fill("KODEX 200"); await ap.locator(".asb-item", { hasText: "069500" }).first().click(); await ap.waitForSelector(".picked"); a.note(`고른 종목: ${await ap.textContent(".picked")}`);
    const t = ap.locator("form table.form-table"), n = t.locator("input[type=number]");
    a.note(`거래 종류 선택지: ${(await t.locator("select").nth(1).innerText()).replace(/\n/g, ", ")}, 입력 칸 ${await t.locator("input, select").count()}개`);
    await n.nth(0).fill("2"); await n.nth(1).fill("100000"); await a.shot("34_tx"); await ap.click("button:text-is('거래 저장')"); await ap.waitForSelector(".ok", { timeout: 60000 });
    a.note(`계좌 2개와 거래 1건을 넣는 데 만진 칸과 버튼: 최소 ${clicks + 6}번`);
  });
  await a.step("홈", async () => { await a.see("/", "35_home", ".home-total"); a.note(`기록 후 홈: ${(await ap.locator(".month").innerText()).replace(/\n+/g, " | ")}`); });
  await a.step("계획", () => a.see("/plan", "36_plan", ".calc-big"));
  await a.step("절세", async () => { await a.see("/tax", "37_tax"); a.note(`절세 첫 부분: ${(await ap.locator("main").innerText()).replace(/\n+/g, " | ").slice(0, 900)}`); });
  await a.close();

  // ---- B: 3년차, 연금저축 월 30만원 + 미국 ETF 조금 (연봉 4,800만원) ----
  const b = await person("B"), bp = b.p;
  await b.signup("personab");
  await b.step("자료 넣기", async () => {
    const acc = async (name, type) => (await b.call("/accounts", { name, broker: "toss", account_type: type })).id;
    const pen = await acc("연금저축", "pension_savings"), gen = await acc("토스 일반", "general");
    const asset = (provider, symbol, name, currency) => b.call("/assets", { provider, symbol, name, asset_class: "etf", currency });
    const kodex = await asset("krx", "069500", "KODEX 200", "KRW"), spy = await asset("yahoo", "SPY", "SPY", "USD");
    for (let m = 1; m <= 12; m++) if (m !== 7) await b.call("/transactions", { account_id: pen, asset_id: kodex.id, trade_date: `2026-${String(m).padStart(2, "0")}-05`, kind: "buy", quantity: 3, price: 100000, amount: 0, fee: 0, tax: 0, fx_rate: null, memo: "" });
    for (const d of ["2026-03-10", "2026-09-10"]) await b.call("/transactions", { account_id: gen, asset_id: spy.id, trade_date: d, kind: "buy", quantity: 1, price: 650, amount: 0, fee: 0, tax: 0, fx_rate: null, memo: "" });
    await b.call("/plan", { salary: 48000000, decided_tax: null, pension_savings: 300000, isa: 0, irp: 0, general: 100000 }, "put");
  });
  for (const [u, n, r] of [["/", "40_home", ".home-total"], ["/plan", "41_plan", ".calc-big"], ["/portfolio", "42_portfolio", "table.wide"], ["/tax", "43_tax", ".pg"], ["/records", "44_records"], ["/learn", "45_learn"]]) await b.step(u, () => b.see(u, n, r));
  await b.step("홈 환급", async () => { await bp.goto(`${B}/`); await bp.waitForSelector(".home-total"); const t = await bp.locator("main").innerText(); b.note(`홈에 환급이라는 글자: ${t.includes("환급") || t.includes("돌려")}`); });
  await b.step("절세 숫자", async () => {
    await bp.goto(`${B}/tax`); await bp.waitForSelector(".pg", { timeout: 60000 }); b.note(`절세 요약: ${(await bp.locator(".pg").first().innerText()).replace(/\n+/g, " | ").slice(0, 900)}`);
    b.note(`같은 사람의 적립 계획 환급: ${(await b.call("/plan", null, "get")).result.refund}`);
  });
  await b.step("관심 종목", async () => {
    await bp.goto(`${B}/watch`); await bp.waitForSelector(".start tbody tr"); await bp.locator(".start tbody tr").first().locator("button").click(); await bp.waitForSelector(".wtable tbody tr", { timeout: 180000 });
    await bp.waitForFunction(() => !document.body.textContent.includes("불러오는 중"), null, { timeout: 180000 }); await b.see("/watch", "46_watch", ".wtable tbody tr");
  });
  await b.step("적정주가", async () => {
    await bp.goto(`${B}/valuation`);
    for (const s of ["삼성전자", "코카콜라"]) { const t = Date.now(); await bp.click(`main button:has-text('${s}')`); await bp.waitForSelector(".ez-title, main .error", { timeout: 90000 }); await bp.waitForTimeout(800); b.note(`${s} ${Date.now() - t}ms: ${(await bp.locator("main").innerText()).replace(/\n+/g, " | ").slice(60, 420)}`); }
    await b.shot("47_valuation"); await bp.setViewportSize(PHONE); await b.shot("47_valuation", "mobile"); await bp.setViewportSize(DESK);
  });
  await b.step("시세", () => b.see("/market", "48_market", "main .quote"));
  await b.close();
}
try { await run(); } catch (e) { report.problems.push(`실행 ${e.message}`); console.error(e); } finally {
  await br?.close().catch(() => {}); stop(); await new Promise((r) => setTimeout(r, 500));
  const log = fs.readFileSync(path.join(tmp, "api.log"), "utf8"); report.traceback = (log.match(/^Traceback/gm) ?? []).length;
  if (report.traceback) fs.writeFileSync(path.join(OUT, "api-error.log"), log.slice(log.indexOf("Traceback"), log.indexOf("Traceback") + 6000));
  report.problems = [...new Set(report.problems)]; fs.writeFileSync(path.join(OUT, "report.json"), JSON.stringify(report, null, 1));
  try { fs.rmSync(tmp, { recursive: true, force: true }); } catch { /* 잠긴 파일은 임시 폴더에 남김 */ }
}
console.log(`캡처 ${fs.readdirSync(OUT).filter((f) => f.endsWith(".png")).length}장, 문제 ${report.problems.length}건\n${report.problems.join("\n")}`);
