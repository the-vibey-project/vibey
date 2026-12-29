import type { GateAnswer, GateSummary } from "../types.js";

export interface GateInterface {
  readonly summary: GateSummary;
  readonly id: string;
  readonly spends: boolean;
  answer(answer: Record<string, unknown>, requestId?: string): Promise<GateAnswer>;
}
