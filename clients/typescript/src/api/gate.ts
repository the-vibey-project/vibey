import { randomUUID } from "node:crypto";
import { HubError } from "../errors/hub-error.js";
import { SpendNeedsHost } from "../errors/spend-needs-host.js";
import type { TransportInterface } from "../hub/interfaces/transport-interface.js";
import type { GateInterface } from "./interfaces/gate-interface.js";
import type { GateAnswer, GateSummary } from "./types.js";

/** One open gate. */
export class Gate implements GateInterface {
  readonly summary: GateSummary;
  readonly #transport: TransportInterface;

  constructor(transport: TransportInterface, summary: GateSummary) {
    this.#transport = transport;
    this.summary = summary;
  }

  get id(): string {
    return this.summary.gate_id;
  }

  /** The rule of the hub's `HubScopePolicy.action_for_gate`; the hub enforces it. */
  get spends(): boolean {
    const { kind, options } = this.summary;
    const optIn = options.length === 2 && options.includes("local_only") && options.includes("deploy");
    return kind === "budget_exhausted" || kind.startsWith("deploy_") || optIn;
  }

  async answer(answer: Record<string, unknown>, requestId: string = randomUUID()): Promise<GateAnswer> {
    try {
      return await this.#transport.call<GateAnswer>("answer_gate", {
        path: { gate_id: this.id },
        body: { answer, request_id: requestId },
        repeatable: true,
      });
    } catch (error) {
      if (error instanceof HubError && error.status === 403 && this.spends) throw new SpendNeedsHost(this.id);
      throw error;
    }
  }
}
