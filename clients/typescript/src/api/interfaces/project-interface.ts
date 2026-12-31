import type { Budget, Digest, LedgerEvent, ProjectStatus, Queue, Schemas } from "../types.js";
import type { GateInterface } from "./gate-interface.js";

export interface EventOptions {
  /** Events after this `seq`; 0 is the start. */
  readonly after?: number;
  /** False stops once caught up. */
  readonly follow?: boolean;
  readonly intervalMs?: number;
  readonly signal?: AbortSignal;
}

export interface LedgerFilter {
  readonly text?: string;
  readonly kind?: string;
  readonly actor?: string;
  readonly limit?: number;
}

export interface ProjectInterface {
  readonly id: string;
  status(): Promise<ProjectStatus>;
  digest(): Promise<Digest>;
  budget(): Promise<Budget>;
  queue(): Promise<Queue>;
  bump(jobId: string): Promise<Schemas["Bump"]>;
  searchLedger(filter?: LedgerFilter): Promise<Schemas["LedgerSearch"]>;
  events(options?: EventOptions): AsyncGenerator<LedgerEvent, void, void>;
  gates(): Promise<GateInterface[]>;
  inputs(): Promise<Schemas["RunInputList"]>;
  addInput(body: Schemas["InputBody"]): Promise<Schemas["RunInput"]>;
  skipDesign(body?: Partial<Schemas["ProjectBuildBody"]>): Promise<Schemas["Message"]>;
  startWork(): Promise<Schemas["Message"]>;
  pauseWork(): Promise<Schemas["Message"]>;
  abandon(options: { reason: string; dryRun?: boolean }): Promise<Schemas["Abandonment"]>;
}
