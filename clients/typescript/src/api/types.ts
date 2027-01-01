import type { components } from "../generated/hub-api.js";

export type Schemas = components["schemas"];
/** What `projects.create` takes. The hub defaults the rest, so a caller need not name them. */
export type NewProject = Pick<Schemas["ProjectStartBody"], "name" | "intake"> &
  Partial<Schemas["ProjectStartBody"]>;
export type ProjectSummary = Schemas["ProjectList"][number];
export type ProjectStatus = Schemas["ProjectStatus"];
export type Digest = Schemas["Digest"];
export type Budget = Schemas["Budget"];
export type Queue = Schemas["Queue"];
export type LedgerPage = Schemas["LedgerPage"];
export type LedgerEvent = LedgerPage["events"][number];
export type GateSummary = Schemas["GateList"]["gates"][number];
export type GateAnswer = Schemas["GateAnswer"];
