import type { ProjectSummary, Schemas } from "../types.js";
import type { ProjectInterface } from "./project-interface.js";

export interface ProjectsInterface {
  list(): Promise<ProjectSummary[]>;
  get(projectId: string): ProjectInterface;
  create(body: Schemas["ProjectStartBody"]): Promise<ProjectInterface>;
}
