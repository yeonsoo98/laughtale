import { useEffect, useRef } from "react";
import {
  AreaSeries, CandlestickSeries, ColorType, createChart, LineSeries,
  type IChartApi, type ISeriesApi, type UTCTimestamp,
} from "lightweight-charts";
import type { Bar } from "../lib/api";

const toTime = (d: string) => (Date.parse(d) / 1000) as UTCTimestamp;

function baseChart(el: HTMLElement, height: number): IChartApi {
  return createChart(el, {
    height,
    autoSize: true,
    layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#6a7380", fontFamily: getComputedStyle(document.documentElement).fontFamily, fontSize: 12, attributionLogo: false },
    grid: { vertLines: { visible: false }, horzLines: { color: "#eef0f2" } },
    handleScroll: { vertTouchDrag: false },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true },
    // 큰 값(원화 코인 등)은 정수 + 천 단위 구분, 작은 값은 소수 2자리
    localization: {
      priceFormatter: (v: number) =>
        v.toLocaleString("ko-KR", { maximumFractionDigits: Math.abs(v) >= 1000 ? 0 : 2 }),
    },
  });
}

/** 캔들 차트. 차트와 시리즈는 한 effect 에서 같이 만들고 같이 지운다 (데이터만 별도 갱신). */
export function CandleChart({ bars, height = 380 }: { bars: Bar[]; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<"Candlestick"> | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    const c = baseChart(ref.current, height);
    // 한국식 색: 상승 빨강, 하락 파랑
    series.current = c.addSeries(CandlestickSeries, {
      upColor: "#e0393e", borderUpColor: "#e0393e", wickUpColor: "#e0393e",
      downColor: "#2b62dd", borderDownColor: "#2b62dd", wickDownColor: "#2b62dd",
    });
    chart.current = c;
    return () => { c.remove(); chart.current = null; series.current = null; };
  }, [height]);

  useEffect(() => {
    series.current?.setData(
      bars.map((b) => ({ time: toTime(b.date), open: b.open, high: b.high, low: b.low, close: b.close })),
    );
    chart.current?.timeScale().fitContent();
  }, [bars]);

  return <div ref={ref} className="chart" />;
}

export type LinePoint = { date: string; value: number };
type LineSpec = { name: string; color: string; points: LinePoint[] };

/** 여러 선 비교 차트. 시리즈 구성이 바뀌면 차트를 다시 만든다. */
const short = (v: number) => {
  const a = Math.abs(v);
  if (a >= 1e8) return `${(v / 1e8).toLocaleString("ko-KR", { maximumFractionDigits: 2 })}억`;
  if (a >= 1e6) return `${Math.round(v / 1e4).toLocaleString("ko-KR")}만`;
  return v.toLocaleString("ko-KR", { maximumFractionDigits: a >= 1000 ? 0 : 2 });
};

export function LineChart({ series, height = 320, area = false }: { series: LineSpec[]; height?: number; area?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    const c = baseChart(ref.current, height);
    c.applyOptions({ localization: { priceFormatter: short } });
    series.forEach((s, i) => {
      const common = { lineWidth: 2 as const, priceLineVisible: false, lastValueVisible: series.length < 4 };
      (area && i === 0
        ? c.addSeries(AreaSeries, { ...common, lineColor: s.color, topColor: `${s.color}33`, bottomColor: `${s.color}00` })
        : c.addSeries(LineSeries, { ...common, color: s.color })
      ).setData(s.points.map((p) => ({ time: toTime(p.date), value: p.value })));
    });
    c.timeScale().fitContent();
    return () => c.remove();
  }, [series, height, area]);

  return <div ref={ref} className="chart" />;
}
