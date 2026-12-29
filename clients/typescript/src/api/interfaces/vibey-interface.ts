import type { EngineInterface } from "../../engine/interfaces/engine-interface.js";
import type { Schemas } from "../types.js";
import type { GateInterface } from "./gate-interface.js";
import type { ProjectsInterface } from "./projects-interface.js";

export interface VibeyInterface {
  readonly engine: EngineInterface;
  readonly projects: ProjectsInterface;
  gates(): Promise<GateInterface[]>;
  live(): Promise<Schemas["Health"]>;
  ready(): Promise<Schemas["Health"]>;
  doctor(): Promise<Schemas["DoctorReport"]>;
  loops(): Promise<Schemas["Loops"]>;
  lanes(): Promise<Schemas["LaneList"]>;
  tailLane(path: string, after?: number): Promise<Schemas["LaneTail"]>;
  chat(body: Schemas["ChatMessageBody"]): Promise<Schemas["ChatReply"]>;
  searchWeb(body: Schemas["WebSearchBody"]): Promise<Schemas["WebSearchResults"]>;
  fetchWebPage(body: Schemas["WebFetchBody"]): Promise<Schemas["WebPage"]>;
}
