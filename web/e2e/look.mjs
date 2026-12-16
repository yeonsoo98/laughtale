/** 화면 몇 개만 빠르게 찍기 (개발 서버 5173 이 켜져 있을 때, 로그인 전 화면). 실행: node e2e/look.mjs learn intro */
import { chromium } from "playwright-core";
const b = await chromium.launch({ channel: "msedge" });
for (const [tag, width] of [["pc", 1440], ["m", 390]]) {
  const p = await b.newPage({ viewport: { width, height: 900 }, locale: "ko-KR" });
  p.on("pageerror", (e) => console.log("화면 오류", e.message));
  for (const u of process.argv.slice(2).map((x) => "/" + x.replace(/^\//, ""))) {
    await p.goto("http://localhost:5173" + u); await p.waitForSelector(".rb-map", { timeout: 20000 }); await p.waitForTimeout(1500);
    console.log(tag, u, "넘침", await p.evaluate(() => document.documentElement.scrollWidth - innerWidth));
    for (const [n, s] of [["rb", ".rb"], ["price", ".lp-price"], ["calc", ".lp-calc"]]) if (await p.locator(s).count()) await p.locator(s).first().screenshot({ path: `e2e/out/look_${tag}_${u.slice(1)}_${n}.png` });
  }
}
await b.close();
