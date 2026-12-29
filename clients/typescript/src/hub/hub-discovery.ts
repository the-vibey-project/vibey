import type { EngineInterface } from "../engine/interfaces/engine-interface.js";
import { VibeyError } from "../errors/vibey-error.js";
import type { HubAddress, HubDiscoveryInterface } from "./interfaces/hub-discovery-interface.js";

/** Asks the engine where its hub is (`vibey hub status --json`), which checks the hub's lock. */
export class HubDiscovery implements HubDiscoveryInterface {
  static readonly API_VERSION = "1";

  readonly #engine: Pick<EngineInterface, "run">;

  constructor(engine: Pick<EngineInterface, "run">) {
    this.#engine = engine;
  }

  async find(startHub: boolean): Promise<HubAddress> {
    let status = await this.#status();
    if (status.state !== "running" && startHub) {
      const started = await this.#engine.run(["hub", "start"]);
      if (started.code !== 0) throw new VibeyError(`the hub did not start: ${started.stderr.trim()}`, started.code);
      status = await this.#status();
    }
    if (status.state !== "running") {
      throw new VibeyError(`the hub is ${status.state}; run \`vibey hub start\`, or connect with startHub`, 3);
    }
    if (status.api_version !== HubDiscovery.API_VERSION) {
      throw new VibeyError(`this package speaks hub API ${HubDiscovery.API_VERSION}, not ${status.api_version}`, 78);
    }
    if (!status.url) throw new VibeyError("the hub does not listen on this computer's loopback", 78);
    return { url: status.url, certificate: status.certificate, agentTokenFile: status.agent_token_file };
  }

  async #status(): Promise<{
    state: string;
    url: string | null;
    api_version: string;
    certificate: string | null;
    agent_token_file: string;
  }> {
    const said = await this.#engine.run(["hub", "status", "--json"]);
    if (said.code === 0 || said.code === 3) {
      try {
        return JSON.parse(said.stdout);
      } catch {
        // Falls through: an engine too old to know `--json` answers in words.
      }
    }
    throw new VibeyError(`could not ask about the hub (is the engine up to date?): ${said.stderr.trim()}`, said.code || 1);
  }
}
