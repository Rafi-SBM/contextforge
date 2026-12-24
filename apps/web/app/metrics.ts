export type EvaluationPoint = {
  mode: string;
  success_rate: number;
  negative_transfer_count: number;
  memory_growth: number;
};

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function evaluationChartData(rows: EvaluationPoint[]) {
  return rows.map((row) => ({
    mode: row.mode.replaceAll("_", " "),
    success: Math.round(row.success_rate * 100),
    negativeTransfer: row.negative_transfer_count,
    memoryGrowth: row.memory_growth,
  }));
}
