import { Engine } from "../engine/engine.js";
import type { EngineInterface } from "../engine/interfaces/engine-interface.js";
import { HubDiscovery } from "../hub/hub-discovery.js";
import { TokenFile } from "../hub/token-file.js";
import { Transport } from "../hub/transport.js";
import type { TransportInterface } from "../hub/interfaces/transport-interface.js";
import { Gate } from "./gate.js";
import type { VibeyInterface } from "./interfaces/vibey-interface.js";
import { Projects } from "./projects.js";
import type { Schemas } from "./types.js";

/** vibey, through the hub on this computer, holding the agent token's scopes and no more. */
export class Vibey implements VibeyInterface {
  readonly engine: EngineInterface;
  readonly projects: Projects;
  readonly #transport: TransportInterface;

  constructor(transport: TransportInterface, engine: EngineInterface = new Engine()) {
    this.#transport = transport;
    this.engine = engine;
    this.projects = new Projects(transport);
  }

  static async connect(options: { startHub?: boolean; engine?: EngineInterface } = {}): Promise<Vibey> {
    const engine = options.engine ?? new Engine();
    const hub = await new HubDiscovery(engine).find(options.startHub === true);
    const transport = new Transport(hub.url, new TokenFile(hub.agentTokenFile), hub.certificate);
    return new Vibey(transport, engine);
  }

  async gates(): Promise<Gate[]> {
    const list = await this.#transport.call<Schemas["GateList"]>("list_gates");
    return list.gates.map((summary) => new Gate(this.#transport, summary));
  }

  live(): Promise<Schemas["Health"]> {
    return this.#transport.call("health_live");
  }

  ready(): Promise<Schemas["Health"]> {
    return this.#transport.call("health_ready");
  }

  doctor(): Promise<Schemas["DoctorReport"]> {
    return this.#transport.call("run_doctor");
  }

  loops(): Promise<Schemas["Loops"]> {
    return this.#transport.call("list_loops");
  }

  lanes(): Promise<Schemas["LaneList"]> {
    return this.#transport.call("list_lanes");
  }

  tailLane(path: string, after?: number): Promise<Schemas["LaneTail"]> {
    return this.#transport.call("tail_lane", { query: { path, after } });
  }

  chat(body: Schemas["ChatMessageBody"]): Promise<Schemas["ChatReply"]> {
    return this.#transport.call("send_chat_message", { body });
  }

  searchWeb(body: Schemas["WebSearchBody"]): Promise<Schemas["WebSearchResults"]> {
    return this.#transport.call("search_web", { body });
  }

  fetchWebPage(body: Schemas["WebFetchBody"]): Promise<Schemas["WebPage"]> {
    return this.#transport.call("fetch_web_page", { body });
  }
}
