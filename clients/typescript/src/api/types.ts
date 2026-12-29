import type { components } from "../generated/hub-api.js";

export type Schemas = components["schemas"];
export type ProjectSummary = Schemas["ProjectList"][number];
export type ProjectStatus = Schemas["ProjectStatus"];
export type Digest = Schemas["Digest"];
export type Budget = Schemas["Budget"];
export type Queue = Schemas["Queue"];
export type LedgerPage = Schemas["LedgerPage"];
export type LedgerEvent = LedgerPage["events"][number];
export type GateSummary = Schemas["GateList"]["gates"][number];
export type GateAnswer = Schemas["GateAnswer"];
