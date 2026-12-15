import { useEffect, useRef } from "react";
import {
  CandlestickSeries, ColorType, createChart, LineSeries,
  type IChartApi, type ISeriesApi, type UTCTimestamp,
} from "lightweight-charts";
import type { Bar } from "../lib/api";

const toTime = (d: string) => (Date.parse(d) / 1000) as UTCTimestamp;

function baseChart(el: HTMLElement, height: number): IChartApi {
  return createChart(el, {
    height,
    autoSize: true,
    layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#475569" },
    grid: { vertLines: { color: "#eef2f7" }, horzLines: { color: "#eef2f7" } },
    rightPriceScale: { borderVisible: false },
    timeScale: { borderVisible: false },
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
      upColor: "#e5484d", borderUpColor: "#e5484d", wickUpColor: "#e5484d",
      downColor: "#3e63dd", borderDownColor: "#3e63dd", wickDownColor: "#3e63dd",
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
export function LineChart({ series, height = 320 }: { series: LineSpec[]; height?: number }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    const c = baseChart(ref.current, height);
    for (const s of series) {
      c.addSeries(LineSeries, { color: s.color, lineWidth: 2, title: s.name })
        .setData(s.points.map((p) => ({ time: toTime(p.date), value: p.value })));
    }
    c.timeScale().fitContent();
    return () => c.remove();
  }, [series, height]);

  return <div ref={ref} className="chart" />;
}
