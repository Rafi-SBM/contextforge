import { describe, expect, it } from "vitest";
import { evaluationChartData, formatPercent } from "./metrics";

describe("evaluation metrics", () => {
  it("formats rates and prepares chart data without losing mode labels", () => {
    expect(formatPercent(0.75)).toBe("75%");
    expect(evaluationChartData([{ mode: "raw_replay", success_rate: 0.5, negative_transfer_count: 2, memory_growth: 1 }])).toEqual([
      { mode: "raw replay", success: 50, negativeTransfer: 2, memoryGrowth: 1 },
    ]);
  });
});
