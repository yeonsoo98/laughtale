/** 기능 테스트: 임시 DB 로 서버를 띄우고 실제 브라우저(Edge)로 처음부터 끝까지 사용.
 *  실행: cd web; npm run e2e            화면 캡처는 web/e2e/out (git 제외)
 *  실제 시세를 받으므로 인터넷 필요. 개발 서버(8000, 5173)와 다른 포트를 써서 같이 띄워도 됨 */
import { chromium } from "playwright-core";
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const WEB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const BACK = path.resolve(WEB, "../backend");
const OUT = path.join(WEB, "e2e", "out");
const API_PORT = 8011, WEB_PORT = 5181, B = `http://localhost:${WEB_PORT}`;
const win = process.platform === "win32";
const py = path.join(BACK, ".venv", win ? "Scripts/python.exe" : "bin/python");
fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "laughtale-e2e-"));
const env = {
  ...process.env, PYTHONUTF8: "1", LT_ENV: "dev", LT_ENFORCE_PLANS: "false", LT_ALLOW_SIGNUP: "true", LT_SMTP_HOST: "",
  LT_DATABASE_URL: `sqlite:///${tmp.replaceAll("\\", "/")}/e2e.db`, LT_PUBLIC_URL: B, LT_API_URL: `http://localhost:${API_PORT}`,
};
const apiLog = path.join(OUT, "api.log"), webLog = path.join(OUT, "web.log");
const start = (cmd, args, cwd, log) => {
  const fd = fs.openSync(log, "w");
  return spawn(cmd, args, { cwd, env, stdio: ["ignore", fd, fd] });
};
// 개발 서버와 부딪히지 않게 빌드 결과물로 테스트 (실제 배포와 같은 파일)
const built = spawnSync(process.execPath, ["node_modules/vite/bin/vite.js", "build"], { cwd: WEB, env, encoding: "utf8" });
if (built.status !== 0) { console.error(built.stdout, built.stderr); process.exit(1); }
const procs = [
  start(py, ["-m", "uvicorn", "laughtale.api.main:app", "--port", String(API_PORT)], BACK, apiLog),
  start(process.execPath, ["node_modules/vite/bin/vite.js", "preview", "--port", String(WEB_PORT), "--strictPort"], WEB, webLog),
];
const stop = () => procs.forEach((p) => (win ? spawnSync("taskkill", ["/pid", String(p.pid), "/t", "/f"], { stdio: "ignore" }) : p.kill()));

let pass = 0;
const fails = [], problems = [];
const check = (name, cond, extra = "") => { if (cond) { pass++; console.log("통과  " + name); } else { fails.push(name); console.log(`실패  ${name} ${extra}`); } };
let br, ctx, p, injected = false; // injected: 일부러 만든 오류
const shot = (n, q = p) => q.screenshot({ path: path.join(OUT, `${n}.png`), fullPage: true });
/** 한 단계. 실패해도 다음 단계는 계속 */
const step = async (name, fn) => {
  try { await fn(); } catch (e) { fails.push(name); console.log(`실패  ${name}: ${String(e.message).split("\n").slice(0, 3).join(" ")}`); await shot(`fail_${fails.length}`).catch(() => {}); }
};
const go = async (u) => { await p.goto(B + u); await p.waitForLoadState("networkidle", { timeout: 60000 }).catch(() => {}); };
const main = () => p.locator("main");
const mailLink = async (kind) => {
  for (let i = 0; i < 20; i++) {
    const m = [...fs.readFileSync(apiLog, "utf8").matchAll(new RegExp(`http\\S+/${kind}#\\S+`, "g"))].at(-1);
    if (m) return m[0];
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`${kind} 메일 없음`);
};
const post = async (u, data) => { const r = await p.request.post(`${B}/api${u}`, { data }); if (!r.ok()) throw new Error(`${u} ${r.status()} ${await r.text()}`); return r.json(); };
const pickAsset = async (scope, q, text) => {
  await scope.locator(".asset-search-box input").first().fill(q);
  await scope.locator(".asb-item", { hasText: text }).first().click({ timeout: 30000 });
};

async function run() {
  for (let i = 0; ; i++) {
    const ok = await Promise.all([fetch(`http://localhost:${API_PORT}/api/health`), fetch(B)]).then((r) => r.every((x) => x.ok), () => false);
    if (ok) break;
    if (i > 60) throw new Error("서버가 뜨지 않음, e2e/out 의 로그 확인");
    await new Promise((r) => setTimeout(r, 500));
  }
  br = await chromium.launch({ channel: process.env.E2E_CHANNEL ?? "msedge", headless: true });
  ctx = await br.newContext({ viewport: { width: 1280, height: 900 }, locale: "ko-KR", timezoneId: "Asia/Seoul", acceptDownloads: true });
  p = await ctx.newPage();
  p.setDefaultTimeout(20000);
  const watchPage = (q) => {
    q.on("pageerror", (e) => problems.push(`화면 오류 ${q.url()} ${e.message}`));
    q.on("response", (r) => { if (r.status() >= 500 && !injected) problems.push(`서버 오류 ${r.status()} ${r.url()}`); });
    q.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) problems.push(`콘솔 ${q.url()} ${m.text().slice(0, 300)}`); });
  };
  watchPage(p);
  p.on("dialog", (d) => d.accept(d.type() === "prompt" ? "테스트 묶음" : undefined));

  // ---------- 로그인 전 ----------
  await step("소개 화면", async () => {
    await go("/"); await p.waitForSelector(".pt table");
    check("로그인 전 첫 화면은 소개", p.url().endsWith("/intro"));
    check("요금 표시", (await p.textContent(".pt table")).includes("월 5,900원"));
    await shot("01_intro");
  });
  await step("가입 없이 계산", async () => {
    await p.waitForSelector(".calc-big"); const before = await p.textContent(".calc-big");
    await p.locator(".calc-salary input").first().fill("2800000"); await p.waitForSelector(".calc-warn"); check("월급을 연봉 칸에 넣으면 안내", true);
    await p.click(".calc-bands >> text=7,000만 초과"); check("연봉 구간 선택", (await p.locator(".calc-salary input").first().inputValue()) === "80,000,000");
    await p.locator(".calc-salary input").first().fill("60000000"); await p.waitForFunction((b) => document.querySelector(".calc-big")?.textContent !== b, before);
    check("연봉을 바꾸면 환급도 변경", (await p.textContent(".calc-big")).includes("79"), await p.textContent(".calc-big"));
    await p.waitForSelector(".sim-out", { timeout: 120000 }); await shot("01_intro");
    await p.click("text=비율을 바꿔 매달 모았다면 계산해 보기"); await p.waitForURL(/try/); await p.waitForSelector(".sim-out", { timeout: 120000 });
    const mixRows = await p.waitForFunction(() => document.querySelectorAll(".sim table tbody tr").length === 4, null, { timeout: 30000 }).then(() => 4, async () => p.locator(".sim table tbody tr").count()); check("섞은 자산 4개 결과", mixRows === 4, `${mixRows}줄`); const was = await p.textContent(".sim .home-total");
    await p.click(".seg >> text=100만원"); await p.waitForFunction((b) => document.querySelector(".sim .home-total")?.textContent !== b, was, { timeout: 60000 }); check("금액을 바꾸면 결과 변경", true); await shot("02_try");
    await go("/learn"); await p.waitForSelector(".learn-list details"); await p.click("summary:has-text('연금저축')"); check("설명에 올해 한도", (await p.locator("#pension").textContent()).includes("600만원")); await shot("02_learn");
    await p.click(".rb-map button[aria-label='연봉 5,500만~7,000만']"); const say = await p.textContent(".rb-say"); check("연봉 구간을 누르면 계좌 기준 변경", say.includes("119만원") && say.includes("200만원") && say.includes("75만원"), say);
    check("계좌 기준표는 모두 공식 원문 확인 (IRP 70% 포함)", await p.locator(".rb").count() === 1 && await p.locator(".rb .rb-pending").count() === 0);
    await p.click(".learn-concepts >> text=KRX 금현물"); await p.waitForURL(/learn\/krx-gold/); await p.waitForSelector(".gold .lp-table tbody tr");
    check("금현물 개념: 여섯 칸", await p.locator(".lp-sec").count() === 4 && await p.locator(".lp-one").count() === 1 && await p.locator(".lp-src").count() === 1);
    check("금 세후 비교 네 줄", await p.locator(".gold .lp-table tbody tr").count() === 4);
    const g1 = await p.textContent(".gold .lp-say"); await p.locator(".gold .amount input").fill("50000000");
    await p.waitForFunction((b) => document.querySelector(".gold .lp-say")?.textContent !== b, g1); check("금액을 바꾸면 금 비교 변경", true);
    check("확인 못 한 금 기준은 확인 중", (await p.textContent(".gold")).includes("확인 중") && await p.locator(".lp-pending").count() === 1);
    check("권유 문구 없음", !/사세요|파세요|추천 종목/.test(await p.textContent(".lp"))); await shot("02_learn_gold");
    await go("/learn"); await p.click(".learn-concepts >> text=환율과 해외 투자 수익"); await p.waitForURL(/learn\/fx-effect/); await p.waitForSelector(".fx-bar", { timeout: 90000 });
    check("환율 개념: 기간별 실제 수익률 네 줄", await p.locator(".fx-bar").count() === 4);
    const s1 = await p.textContent(".lp-split"); await p.locator(".lp-knob input[type=range]").nth(3).fill("1200"); await p.waitForFunction((b) => document.querySelector(".lp-split")?.textContent !== b, s1);
    check("환율을 바꾸면 환율 몫 변경", (await p.textContent(".lp-split")).includes("-")); await shot("02_learn_fx");
    await go("/learn/fx-hedge"); await p.waitForSelector(".lp-table tbody tr"); check("환헤지 개념: 기간별 표", await p.locator(".lp-table tbody tr").count() === 4);
    await go("/learn/kimchi-premium"); await p.waitForSelector(".lp-split"); check("김치프리미엄: 로그인 전 공개 화면에는 시세 없음", (await p.textContent(".lp")).includes("로그인하면") && await p.locator(".sc").count() === 0);
    await go("/learn/duration"); await p.waitForSelector(".dur-bars > div"); check("듀레이션: 만기별 여섯 줄", await p.locator(".dur-bars > div").count() === 6);
    const dur = await p.textContent(".lp-split"); await p.locator(".lp-sec").nth(2).locator("input[type=range]").first().fill("30");
    await p.waitForFunction((b) => document.querySelector(".lp-split")?.textContent !== b, dur); check("만기를 바꾸면 듀레이션 변경", true);
    await go("/learn/bond-etf"); await p.waitForSelector(".lp-table tr.on", { timeout: 90000 }); check("채권 ETF: 2022년 장기채 큰 하락", (await p.textContent(".lp-table tr.on")).includes("-31"));
    await go("/learn/rates-read"); await p.waitForSelector(".sc svg path", { timeout: 90000 }); check("국채 금리 그래프와 출처", (await p.textContent(".lp")).includes("H.15"));
    check("키 없는 국고채는 이유 표시", (await p.textContent(".lp")).includes("ECOS 키")); await shot("02_learn_rates");
    await go("/learn/irp-bond"); await p.waitForSelector(".lp-split"); check("IRP 규칙: 로그인 전 안내", (await p.textContent(".lp")).includes("로그인하면"));
    await go("/learn/us-rates"); await p.waitForSelector(".lp-table tbody tr", { timeout: 90000 }); check("미국 금리: 만기 네 줄, 지금과 1년 전", await p.locator(".lp-table tbody tr").count() === 4);
    await go("/learn/yield-spread"); await p.waitForSelector(".sc svg rect", { timeout: 90000 });
    check("금리차: 침체 기간 회색 띠와 역전 표", await p.locator(".sc svg rect").count() >= 5 && (await p.textContent(".lp")).includes("2022-07"));
    check("침체 날짜는 원문 확인 전 확인 중", (await p.textContent(".lp")).includes("확인 중")); await shot("02_learn_spread");
    await go("/learn/vol-drag"); await p.waitForSelector(".lp-split"); const vd = await p.textContent(".lp-split");
    check("변동성 끌림: 3배 실제가 기대보다 나쁨", /실제3배[-−]\d+%/.test(vd.replace(/\s/g, "")), vd);
    await go("/learn/leverage-history"); await p.waitForSelector(".lp-table tr.on", { timeout: 120000 });
    check("실제 역사: 2022년 3배 큰 손실, 실제 ETF 와 비교", (await p.textContent(".lp-table tr.on")).includes("-3") && (await p.textContent(".lp-table")).includes("TQQQ"));
    await p.click(".seg >> text=닷컴 붕괴 2000"); await p.waitForFunction(() => document.querySelector(".lp-table th")?.textContent?.startsWith("2000"), null, { timeout: 120000 });
    check("구간을 바꾸면 다시 계산 (닷컴: 3배 거의 전부 잃음)", (await p.textContent(".lp-table tr.on")).includes("-100%")); await shot("02_learn_leverage");
    await go("/learn"); await p.waitForSelector(".macro-table tbody tr", { timeout: 180000 });
    const mt = await p.textContent(".macro");
    check("오늘의 거시경제: 지표 3개 이상, 한 줄, 기준 시각과 출처", await p.locator(".macro-table tbody tr").count() >= 3 && await p.locator(".macro-lines li").count() >= 1 && mt.includes("기준. 출처:"), mt.slice(0, 200));
    check("오늘의 거시경제: AI 키가 없으면 AI 칸 숨김, 권유 문구 없음", await p.locator(".macro-ai").count() === 0 && !/사세요|파세요|매수하|매도하/.test(mt));
    check("오늘의 거시경제: 일정은 원문 링크 또는 확인 중", await p.locator(".macro-sub li a, .macro-sub li .rb-pending").count() >= 1);
    await shot("02_learn_macro");
    await go("/learn/leverage-rules"); await p.waitForSelector(".lev-rules tr"); check("레버리지 규제: 원문 링크와 확인 중", await p.locator(".lev-rules tr").count() >= 6 && await p.locator(".lev-rules .rb-pending").count() >= 1);
  });
  await step("가입", async () => {
    await go("/signup");
    const i = p.locator("form.login-card input");
    for (const [n, v] of [[0, "e2euser"], [1, "password123"], [2, "password123"], [3, "e2e@example.com"]]) await i.nth(n).fill(v);
    check("동의 전 가입 불가", await p.locator("form button").isDisabled());
    await i.nth(4).check(); await p.click("form button"); await p.waitForSelector(".shell");
    await p.waitForSelector(".start"); check("첫 사용자에게 시작 안내", true); await shot("03_first_home");
  });

  // ---------- 빈 상태 ----------
  for (const [u, t] of [["/portfolio", "계좌, 거래"], ["/tax", "절세"], ["/records", "기록"], ["/watch", "관심 종목"], ["/market", "시세 차트"], ["/valuation", "적정주가 확인"], ["/plan", "적립 계획"], ["/learn", "배우기"], ["/try", "매달 모았다면"], ["/forecast", "예측 검증"], ["/leaders", "주도주"], ["/account", "내 계정"]]) {
    await step(`빈 상태 ${u}`, async () => {
      await go(u); await main().locator("h2").first().waitFor();
      check(`빈 상태 ${t}`, (await main().locator("h2").first().textContent()) === t && await main().locator(".error").count() === 0, await main().locator(".error").allTextContents().then(String));
    });
  }

  await step("적립 계획", async () => {
    await go("/plan"); await p.click(".calc-fill >> text=월 50만원"); await p.click("text=이 계획으로 저장"); await p.waitForSelector(".month"); check("계획 저장", (await p.textContent(".month")).includes("50만원")); check("올해 쌓은 환급액 표시", (await p.textContent(".refund-now")).includes("0원")); await shot("04_plan");
    await p.click(".month-act >> text=계획대로 넣었음"); await p.waitForSelector(".month-say >> text=계획 완료");
    const refund = await p.textContent(".refund-now b"); check("한 번 눌러 넣었음 기록, 환급액 증가", refund === "33,000원", refund); await shot("04_plan_done");
    await p.click(".month-act >> text=금액이 다름"); await p.locator(".month-edit input").first().fill("100000"); await p.click("text=이 금액으로 저장"); await p.waitForSelector(".month-say b:text-is('10만원')"); check("넣은 금액 고치기", (await p.textContent(".refund-now b")) === "16,500원");
    await p.click(".month-act >> text=표시 지우기"); await p.waitForSelector(".month-say b:text-is('50만원')"); check("넣었음 표시 지우기", (await p.textContent(".refund-now b")) === "0원");
    const dots = p.locator(".month-dots button"); await dots.nth(10).click(); await p.click(".month-act >> text=계획대로 넣었음"); await p.waitForSelector(".month-say >> text=계획 완료"); check("지난달도 표시", (await dots.nth(10).getAttribute("class")).includes("on"));
    await go("/plan"); await p.waitForSelector(".month"); check("표시 유지", (await p.locator(".month-dots button").nth(10).getAttribute("class")).includes("on")); check("계획 유지", (await p.locator(".calc-row strong").first().textContent()) === "20만원");
  });

  // ---------- 계좌, 거래 ----------
  await step("계좌 만들기", async () => {
    await go("/portfolio");
    await p.fill("input[placeholder^='계좌 이름']", "토스 일반"); await p.click("text=계좌 추가");
    await p.waitForSelector("td:text-is('토스 일반')");
    await p.fill("input[placeholder^='계좌 이름']", "토스 일반"); await p.click("text=계좌 추가"); await p.waitForSelector(".error");
    check("같은 이름 계좌 거절", true);
    await go("/portfolio");
    await p.fill("input[placeholder^='계좌 이름']", "내 ISA"); await p.locator("form.toolbar select").nth(1).selectOption("isa"); await p.click("text=계좌 추가");
    await p.waitForSelector("td:text-is('내 ISA')"); check("계좌 2개 생성", true);
  });
  const addTx = async (q, text, f) => {
    if (await p.locator("button:text-is('바꾸기')").count()) await p.click("button:text-is('바꾸기')");
    await pickAsset(main(), q, text); await p.waitForSelector(".picked");
    const t = p.locator("form table.form-table");
    if (f.account) await t.locator("select").nth(0).selectOption({ label: f.account });
    await t.locator("input[type=date]").fill(f.date);
    await t.locator("select").nth(1).selectOption(f.kind);
    const n = t.locator("input[type=number]");
    if (f.qty) await n.nth(0).fill(String(f.qty));
    if (f.price) await n.nth(1).fill(String(f.price));
    if (f.amount) await n.nth(2).fill(String(f.amount));
    await p.click("button:text-is('거래 저장')");
  };
  await step("거래 입력", async () => {
    await go("/portfolio");
    await addTx("SPY", "SPY", { account: "토스 일반", date: "2025-03-10", kind: "buy", qty: 10, price: 560 });
    await p.waitForSelector(".ok", { timeout: 60000 }); check("미국 ETF 매수, 환율 자동", true);
    await addTx("SPY", "SPY", { account: "토스 일반", date: "2026-02-10", kind: "sell", qty: 4, price: 690 });
    await p.waitForFunction(() => document.querySelectorAll("table.wide tbody tr").length === 2, null, { timeout: 60000 }); check("매도", true);
    await addTx("SPY", "SPY", { account: "토스 일반", date: "2026-03-10", kind: "sell", qty: 999, price: 690 });
    await p.waitForSelector("form .error", { timeout: 60000 }); check("보유보다 많은 매도 거절", true, await p.textContent("form .error"));
    await addTx("삼성전자", "005930", { account: "내 ISA", date: "2026-01-05", kind: "buy", qty: 20, price: 120000 });
    await p.waitForFunction(() => document.querySelectorAll("table.wide tbody tr").length === 3); check("국내 주식 매수", true);
    await shot("04_portfolio");
  });
  await step("직접 등록 자산", async () => {
    await p.click("button:text-is('바꾸기')"); await p.click("details.manual summary");
    await p.fill("details.manual input", "정기예금"); await p.click("details.manual button"); await p.waitForSelector(".picked");
    const n = p.locator("form table.form-table input[type=number]"); await n.nth(0).fill("1"); await n.nth(1).fill("5000000");
    await p.click("button:text-is('거래 저장')"); await p.waitForFunction(() => document.querySelectorAll("table.wide tbody tr").length === 4); check("예금 등록", true);
  });
  await step("거래 수정", async () => {
    await p.locator("table.wide tbody tr", { hasText: "삼성전자" }).locator("text=수정").click();
    await p.locator("form table.form-table input[type=number]").nth(0).fill("25"); await p.click("text=수정 저장");
    await p.waitForFunction(() => [...document.querySelectorAll("table.wide tbody tr")].some((r) => r.textContent.includes("삼성전자") && r.textContent.includes("25")));
    check("거래 수정", true);
  });
  await step("CSV", async () => {
    await p.click("summary:has-text('CSV')");
    const head = "date,account,kind,provider,symbol,name,asset_class,currency,quantity,price,amount,fee,tax,fx_rate,memo\n";
    const up = (body) => p.setInputFiles("input[type=file]", { name: "t.csv", mimeType: "text/csv", buffer: Buffer.from(body) });
    await up(head + "2026-01-05,없는 계좌,buy,yahoo,QQQ,QQQ,etf,USD,1,600,,,,1450,\n"); await p.click("button:text-is('확인')"); await p.waitForSelector("text=없는 계좌"); check("CSV 오류 줄 표시", true);
    await up("a,b\n1,2\n"); await p.click("button:text-is('확인')"); await p.waitForSelector("details .error"); check("CSV 형식 오류 안내", true);
    await up(head + "2026-01-05,토스 일반,buy,yahoo,QQQ,나스닥100 ETF,etf,USD,2,600,,,,1450,\n"); await p.click("button:text-is('확인')"); await p.waitForSelector("text=저장 가능");
    await p.click("details button:text-is('저장')"); await p.waitForSelector("text=저장 완료"); check("CSV 저장", true);
  });
  await step("한눈에 보기", async () => {
    await go("/"); await p.waitForSelector(".home-total", { timeout: 120000 });
    const t = await p.textContent(".home"); check("홈에 이번 달 적립", await p.locator(".month").count() === 1); check("보유 종목 요약", ["삼성전자", "정기예금"].every((x) => t.includes(x)));
    await p.click("text=오늘 요약 기록"); await p.waitForSelector(".ok"); check("요약 저장", true); await shot("05_home");
    check("한 장 요약에 환율 몫", await p.locator(".hold-fx").count() === 2 && (await main().textContent()).includes("환율"));
  });

  // ---------- 절세 ----------
  await step("절세", async () => {
    await go("/tax"); await p.waitForSelector("form.block"); const f = p.locator("form.block").first();
    await f.locator("input[type=number]").first().fill("1990"); await f.locator("input[inputmode=numeric]").first().fill("60000000");
    await f.locator("button").click(); await p.waitForSelector("text=저장 완료"); await p.waitForSelector(".pg table, .pg-lead", { timeout: 90000 });
    const t = await main().textContent(); check("해외 매도 반영", t.includes("2026-02-10"));
    const free = await p.locator(".pg tr", { hasText: "ISA 비과세" }).first().textContent(); check("ISA 국내 주식 이익은 한도 사용 0%", free.includes("0.0%"), free); await p.waitForTimeout(1500); await shot("06_tax");
    await go("/tax"); await p.waitForSelector("form.block"); check("내 정보 유지", (await p.locator("form.block input[type=number]").first().inputValue()) === "1990");
    await p.waitForSelector(".gold .lp-table tbody tr"); check("절세 화면 금 비교 카드", await p.locator(".gold .lp-table tbody tr").count() === 4);
    await go("/learn/kimchi-premium"); await p.waitForSelector(".kp-table tbody tr", { timeout: 90000 }); check("김치프리미엄: 로그인하면 코인, 금 세 줄", await p.locator(".kp-table tbody tr").count() === 3);
    check("김치프리미엄 그래프와 출처", await p.locator(".sc svg path").count() >= 2 && (await p.textContent(".lp")).includes("개인 확인용")); await shot("06_kimchi");
    await go("/learn/irp-bond"); await p.waitForSelector(".lp-sec"); await p.waitForFunction(() => /IRP 계좌의 보유 종목|위험자산 비율/.test(document.querySelector(".lp")?.textContent ?? "")); check("IRP 규칙: 로그인 뒤 내 IRP 계산", true);
  });

  // ---------- 기록 ----------
  await step("기록", async () => {
    await go("/records"); const f = p.locator("form.block");
    await f.locator("input[placeholder^='예: SPY']").fill("첫 판단"); await f.locator("textarea").fill("이유"); await p.click("text=기록 저장"); await p.waitForSelector("td:has-text('첫 판단')"); check("기록 저장", true);
    await p.locator("tr", { hasText: "첫 판단" }).locator("text=수정").click(); await f.locator("input[placeholder^='예: SPY']").fill("고친 판단"); await p.click("text=수정 저장"); await p.waitForSelector("td:has-text('고친 판단')"); check("기록 수정", true);
    await p.click("tr.clickable"); await p.waitForSelector(".pg"); check("저장된 요약 열기", true); await shot("07_records");
    const [d] = await Promise.all([p.waitForEvent("download"), p.click("text=전체 기록 내보내기")]);
    const j = JSON.parse(fs.readFileSync(await d.path(), "utf8")); check("내보내기에 거래 5건", j.transactions.length === 5, String(j.transactions.length));
    await p.locator("tr.clickable").locator("text=삭제").click(); await p.waitForFunction(() => !document.querySelector("tr.clickable")); check("저장된 요약 삭제", true);
    await p.locator("tr", { hasText: "고친 판단" }).locator("text=삭제").click(); await p.waitForSelector("text=아직 기록 없음"); check("기록 삭제", true);
  });

  // ---------- 관심 종목 ----------
  await step("관심 종목", async () => {
    await go("/watch"); await p.waitForSelector(".start tbody tr"); await shot("08_watch_empty");
    await p.locator(".start tbody tr").first().locator("button").click(); await p.waitForSelector(".wtable tbody tr", { timeout: 180000 });
    const rows = await p.locator(".wtable tbody tr").count(); check("추천 묶음 담기", rows >= 3, String(rows));
    await p.waitForFunction(() => !document.body.textContent.includes("불러오는 중"), null, { timeout: 180000 });
    check("시세 표시", await p.locator(".wtable td.strong").first().textContent().then((t) => /\d/.test(t)));
    await p.locator("button.calc").first().click(); await p.waitForSelector("tr.calc-row .ez", { timeout: 120000 }); check("적정가 열기", true); await shot("09_watch"); await p.click("text=자세한 계산과 내 판단 기록"); await p.waitForSelector(".an-head", { timeout: 120000 }); check("자세한 계산", true);
    await p.click(".wtabs .plus"); await p.waitForSelector(".wtabs button:has-text('테스트 묶음')"); check("새 묶음", true);
    await pickAsset(main(), "엔비디아", "NVDA"); await p.waitForSelector(".wtable >> text=NVDA", { timeout: 90000 }); check("묶음에 종목 추가", true);
    await p.click("text=목록 붙여넣기로 가져오기"); await p.fill(".paste textarea", "붙여넣기\n테슬라\n아주 이름이 길고 검색되지 않는 비상장 회사 이름 테스트 주식회사 본점"); await p.click("text=종목 찾기");
    await p.waitForSelector(".paste tbody tr", { timeout: 90000 }); await p.click(".paste button:has-text('담기')"); await p.waitForSelector(".wtabs button:has-text('붙여넣기 2')", { timeout: 90000 }); check("목록 붙여넣기 (긴 이름 포함)", true);
  });
  await step("시세 차트", async () => {
    await go("/market"); await pickAsset(main(), "비트코인", "KRW-BTC"); await p.waitForFunction(() => document.querySelector("main .quote")?.textContent.includes("KRW-BTC"), null, { timeout: 60000 }); check("코인 차트", true);
  });

  // ---------- 분석 ----------
  await step("적정주가 확인", async () => {
    await go("/valuation"); await pickAsset(main(), "애플", "AAPL"); await p.waitForSelector(".ez-range", { timeout: 120000 }); check("적정주가 판단", /평소/.test(await p.textContent(".ez-title"))); await shot("11_valuation");
    await pickAsset(main(), "QQQ", "QQQ"); await p.waitForSelector("text=판단하기 어려운 종목", { timeout: 60000 }); check("ETF 는 안내", true);
  });
  await step("예측 검증", async () => {
    await go("/forecast"); await p.click("text=검증 실행"); await p.waitForSelector(".pg-lead", { timeout: 300000 }); check("예측 검증", true); await shot("12_forecast");
  });

  // ---------- 휴대폰 ----------
  await step("휴대폰 로그인 전 화면", async () => {
    const c2 = await br.newContext({ viewport: { width: 390, height: 800 }, locale: "ko-KR" }), m = await c2.newPage();
    for (const u of ["/signup", "/login", "/forgot"]) { await m.goto(B + u); await m.waitForSelector(".login-card"); const over = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth); check(`휴대폰 ${u} 가로 넘침 없음`, over <= 0, `${over}px`); }
    await c2.close();
  });
  await step("휴대폰 화면", async () => {
    const m = await ctx.newPage(); watchPage(m); await m.setViewportSize({ width: 390, height: 800 });
    for (const u of ["/intro", "/try",  "/", "/portfolio", "/tax", "/records", "/watch", "/market", "/valuation", "/plan", "/learn", "/learn/krx-gold", "/learn/fx-effect", "/learn/kimchi-premium", "/learn/duration", "/learn/bond-etf", "/learn/irp-bond", "/learn/yield-spread", "/learn/leverage-history", "/learn/leverage-rules", "/account", "/terms", "/privacy"]) {
      await m.goto(B + u); await m.waitForLoadState("networkidle", { timeout: 60000 }).catch(() => {});
      const over = await m.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      check(`휴대폰 ${u} 가로 넘침 없음`, over <= 0, `${over}px`); await shot(`m_${u.slice(1) || "home"}`, m);
    }
    await m.close();
  });

  // ---------- 오류, 만료 ----------
  await step("실패 안내", async () => {
    await go("/records"); injected = true; await p.route("**/api/records/export", (r) => r.fulfill({ status: 500, body: "x" })); await p.click("text=전체 기록 내보내기"); await p.waitForSelector(".toast"); check("조용한 실패 없음", (await p.textContent(".toast")).includes("문제 발생")); await p.unroute("**/api/records/export"); injected = false;
    await p.route("**/api/**", (r) => r.abort()); await p.click("text=복기할 것만"); await p.waitForSelector(".error"); check("연결 끊김 안내", (await p.textContent(".error")).includes("연결 실패")); await p.unroute("**/api/**");
  });
  await step("로그인 만료", async () => {
    await go("/records"); await ctx.clearCookies(); await p.click("text=복기할 것만"); await p.waitForURL(/login/); check("만료되면 로그인 화면으로", true);
    const i = p.locator("form.login-card input"); await i.nth(0).fill("e2euser"); await i.nth(1).fill("password123"); await p.click("form button"); await p.waitForURL(/records/); check("로그인 후 보던 화면으로", true);
  });

  // ---------- 계정 ----------
  await step("이메일 확인, 재설정", async () => {
    await p.goto(await mailLink("verify")); await p.waitForSelector("text=이메일 확인 완료"); check("이메일 확인", !p.url().includes("#"));
    await go("/account"); await p.waitForSelector(".badge.ok-b"); await p.click("text=로그아웃"); await p.waitForURL(/login|intro/);
    await go("/forgot"); await p.fill("input[type=email]", "e2e@example.com"); await p.click("form button"); await p.waitForSelector(".ok");
    await p.goto(await mailLink("reset")); await p.fill("input[type=password]", "changed-pass1"); await p.click("form button"); await p.waitForSelector("text=변경 완료"); check("비밀번호 재설정", true);
  });
  await step("다른 사용자", async () => {
    await go("/signup"); const i = p.locator("form.login-card input");
    for (const [n, v] of [[0, "second"], [1, "password123"], [2, "password123"], [3, "second@example.com"]]) await i.nth(n).fill(v);
    await i.nth(4).check(); await p.click("form button"); await p.waitForSelector(".shell");
    const acc = await p.request.get(`${B}/api/accounts`).then((r) => r.json()); check("다른 사용자에게 계좌 안 보임", acc.length === 0);
    check("앞사람 화면 입력값 삭제", await p.evaluate(() => !Object.keys(localStorage).some((k) => k === "lt:valuation.asset")));
    const a = await post("/assets", { provider: "manual", symbol: "manual:정기예금", name: "정기예금", asset_class: "cash", currency: "USD" }); check("같은 이름 자산도 따로", a.currency === "USD");
    await go("/account"); await p.click("summary:has-text('탈퇴')"); await p.fill("details input", "password123"); await p.click("details button"); await p.waitForURL(/login|intro/);
    const r = await p.request.post(`${B}/api/auth/login`, { data: { username: "second", password: "password123" } }); check("탈퇴한 계정 로그인 불가", r.status() === 401);
  });
}

try { await run(); } catch (e) { fails.push("실행"); console.error(e); } finally {
  await br?.close().catch(() => {});
  stop();
  await new Promise((r) => setTimeout(r, 500));
  try { fs.rmSync(tmp, { recursive: true, force: true }); } catch { /* 파일이 잠겨 있으면 임시 폴더에 남김 */ }
}
const trace = (fs.readFileSync(apiLog, "utf8").match(/^Traceback/gm) ?? []).length;
if (trace) problems.push(`서버 로그에 예외 ${trace}건 (e2e/out/api.log)`);
console.log(`\n통과 ${pass}, 실패 ${fails.length}${fails.length ? `: ${fails.join(", ")}` : ""}`);
console.log(problems.length ? `문제 ${problems.length}건\n${[...new Set(problems)].join("\n")}` : "화면, 서버 오류 없음");
process.exit(fails.length || problems.length ? 1 : 0);
