/** 앱 아이콘 만들기: public/favicon.svg → png. 로고를 바꿨을 때만 실행 (node e2e/icons.mjs) */
import { chromium } from "playwright-core";
import fs from "node:fs";
const svg = fs.readFileSync(new URL("../public/favicon.svg", import.meta.url), "utf8");
const b = await chromium.launch({ channel: "msedge" }), p = await b.newPage();
for (const [name, size, full] of [["icon-192", 192, false], ["icon-512", 512, false], ["icon-maskable-512", 512, true], ["apple-touch-icon", 180, true]]) {
  await p.setViewportSize({ width: size, height: size });
  // 가장자리를 잘라 쓰는 기기용은 배경을 꽉 채우고 그림을 줄임
  await p.setContent(`<style>*{margin:0}body{background:${full ? "#0a6b4f" : "transparent"};display:grid;place-items:center;height:100vh}svg{width:${full ? 78 : 100}%;height:${full ? 78 : 100}%}</style>${svg}`);
  await p.screenshot({ path: new URL(`../public/${name}.png`, import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"), omitBackground: true });
}
await b.close();
