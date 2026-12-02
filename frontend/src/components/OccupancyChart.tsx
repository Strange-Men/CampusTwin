import { useEffect, useRef } from "react";
import { init, use as registerCharts } from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { Building } from "../api/client";

registerCharts([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);

export function OccupancyChart({ buildings }: { buildings: Building[] }) {
  const element = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!element.current) return;
    const chart = init(element.current);
    chart.setOption({
      grid: { left: 80, right: 25, top: 8, bottom: 15 },
      tooltip: {
        trigger: "axis",
        valueFormatter: (value: number) => `${value}%`,
      },
      xAxis: {
        type: "value",
        max: Math.max(
          100,
          ...buildings.map(
            (b) => Math.ceil((b.occupancy / b.capacity) * 4) * 25,
          ),
        ),
        splitLine: { lineStyle: { color: "#203041" } },
        axisLabel: { color: "#8294ab", fontSize: 10 },
      },
      yAxis: {
        type: "category",
        data: buildings.map((b) => b.name),
        axisLabel: { color: "#9badc1", fontSize: 11 },
        axisTick: { show: false },
        axisLine: { show: false },
      },
      series: [
        {
          type: "bar",
          barWidth: 7,
          showBackground: true,
          backgroundStyle: { color: "#152638" },
          data: buildings.map(
            (b) => +((b.occupancy / b.capacity) * 100).toFixed(1),
          ),
          itemStyle: { color: "#53c8dc", borderRadius: 3 },
        },
      ],
    });
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(element.current);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [buildings]);
  return (
    <div
      ref={element}
      className="occupancy-chart"
      role="img"
      aria-label={
        "各建筑模拟人流容量占比：" +
        buildings
          .map(
            (b) =>
              b.name +
              " " +
              ((b.occupancy / b.capacity) * 100).toFixed(1) +
              "%",
          )
          .join("；")
      }
    />
  );
}
