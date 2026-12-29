import type { TransportInterface } from "../hub/interfaces/transport-interface.js";
import type { ProjectsInterface } from "./interfaces/projects-interface.js";
import { Project } from "./project.js";
import type { ProjectSummary, Schemas } from "./types.js";

export class Projects implements ProjectsInterface {
  readonly #transport: TransportInterface;

  constructor(transport: TransportInterface) {
    this.#transport = transport;
  }

  list(): Promise<ProjectSummary[]> {
    return this.#transport.call("list_projects");
  }

  get(projectId: string): Project {
    return new Project(this.#transport, projectId);
  }

  /** Needs `[hub] projects_root` in your `vibey.toml`: the host chooses the folder. */
  async create(body: Schemas["ProjectStartBody"]): Promise<Project> {
    const created = await this.#transport.call<Schemas["CreatedProject"]>("create_project", { body });
    return this.get(created.project_id);
  }
}
