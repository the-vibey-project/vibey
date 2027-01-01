import type { NewProject, ProjectSummary } from "../types.js";
import type { ProjectInterface } from "./project-interface.js";

export interface ProjectsInterface {
  list(): Promise<ProjectSummary[]>;
  get(projectId: string): ProjectInterface;
  create(body: NewProject): Promise<ProjectInterface>;
}
