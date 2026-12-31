import { setTimeout as sleep } from "node:timers/promises";
import type { TransportInterface } from "../hub/interfaces/transport-interface.js";
import { Gate } from "./gate.js";
import type { EventOptions, LedgerFilter, ProjectInterface } from "./interfaces/project-interface.js";
import type { Budget, Digest, LedgerEvent, LedgerPage, ProjectStatus, Queue, Schemas } from "./types.js";

export class Project implements ProjectInterface {
  readonly id: string;
  readonly #transport: TransportInterface;

  constructor(transport: TransportInterface, id: string) {
    this.#transport = transport;
    this.id = id;
  }

  status(): Promise<ProjectStatus> {
    return this.#transport.call("get_project_status", { path: this.#path });
  }

  digest(): Promise<Digest> {
    return this.#transport.call("get_digest", { query: { project_id: this.id } });
  }

  budget(): Promise<Budget> {
    return this.#transport.call("get_budget", { path: this.#path });
  }

  queue(): Promise<Queue> {
    return this.#transport.call("list_queue", { path: this.#path });
  }

  bump(jobId: string): Promise<Schemas["Bump"]> {
    return this.#transport.call("bump_job", { path: { ...this.#path, job_id: jobId } });
  }

  searchLedger(filter: LedgerFilter = {}): Promise<Schemas["LedgerSearch"]> {
    return this.#transport.call("search_ledger", { path: this.#path, query: { ...filter } });
  }

  /** The ledger in order, with a `seq` cursor, so nothing is skipped or repeated. */
  async *events(options: EventOptions = {}): AsyncGenerator<LedgerEvent, void, void> {
    let cursor = options.after ?? 0;
    while (!options.signal?.aborted) {
      const page = await this.#transport.call<LedgerPage>("read_ledger_after", {
        path: this.#path,
        query: { seq: cursor },
      });
      for (const event of page.events) {
        cursor = event.seq;
        yield event;
      }
      if (page.events.length > 0) continue;
      if (options.follow === false) return;
      try {
        await sleep(options.intervalMs ?? 1000, undefined, options.signal ? { signal: options.signal } : {});
      } catch {
        return;
      }
    }
  }

  async gates(): Promise<Gate[]> {
    const list = await this.#transport.call<Schemas["GateList"]>("list_gates", { query: { project_id: this.id } });
    return list.gates.map((summary) => new Gate(this.#transport, summary));
  }

  inputs(): Promise<Schemas["RunInputList"]> {
    return this.#transport.call("list_inputs", { path: this.#path });
  }

  addInput(body: Schemas["InputBody"]): Promise<Schemas["RunInput"]> {
    return this.#transport.call("add_input", { path: this.#path, body });
  }

  /** Skips the rest of DESIGN: coding starts at once. Only when the person asks for that. */
  skipDesign(body: Partial<Schemas["ProjectBuildBody"]> = {}): Promise<Schemas["Message"]> {
    return this.#transport.call("skip_design", { path: this.#path, body });
  }

  startWork(): Promise<Schemas["Message"]> {
    return this.#transport.call("start_work", { path: this.#path });
  }

  pauseWork(): Promise<Schemas["Message"]> {
    return this.#transport.call("pause_work", { path: this.#path });
  }

  /** A dry run unless `dryRun: false` is said: abandoning cannot be undone. */
  abandon(options: { reason: string; dryRun?: boolean }): Promise<Schemas["Abandonment"]> {
    return this.#transport.call("abandon_project", {
      path: this.#path,
      body: { reason: options.reason, dry_run: options.dryRun !== false },
    });
  }

  get #path(): Record<string, string> {
    return { project_id: this.id };
  }
}
