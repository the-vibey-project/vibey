import { delimiter, join } from "node:path";
import { VibeyError } from "../errors/vibey-error.js";
import type { SystemInterface } from "./interfaces/system-interface.js";
import type { EngineLocatorInterface, FoundEngine } from "./interfaces/engine-locator-interface.js";
import type { UvProviderInterface } from "./interfaces/uv-provider-interface.js";

/** Finds the real Python `vibey`, never this launcher or another one. */
export class EngineLocator implements EngineLocatorInterface {
  /** Set on a version probe; a launcher that sees it exits at once, so two cannot loop. */
  static readonly PROBE = "VIBEY_LAUNCHER_PROBE";

  readonly #system: SystemInterface;
  readonly #uv: UvProviderInterface;
  readonly #self: string | null;

  constructor(system: SystemInterface, uv: UvProviderInterface, self: string | null) {
    this.#system = system;
    this.#uv = uv;
    this.#self = self;
  }

  async find(): Promise<FoundEngine | null> {
    const chosen = this.#system.env["VIBEY_ENGINE_BIN"];
    if (chosen) {
      const found = await this.probe(chosen);
      if (found === null) throw new VibeyError(`VIBEY_ENGINE_BIN is not a vibey engine: ${chosen}`, 78);
      return found;
    }
    for (const directory of (this.#system.env["PATH"] ?? "").split(delimiter).filter(Boolean)) {
      const found = await this.probe(join(directory, "vibey"));
      if (found !== null) return found;
    }
    return this.installed();
  }

  /** The engine uv installed, when its bin directory is not on PATH. */
  async installed(): Promise<FoundEngine | null> {
    const uv = this.#uv.find();
    if (uv === null) return null;
    const bin = await this.#system.capture(uv, ["tool", "dir", "--bin"]);
    return bin.code === 0 ? this.probe(join(bin.stdout.trim(), "vibey")) : null;
  }

  async probe(path: string): Promise<FoundEngine | null> {
    const real = this.#system.executable(path);
    if (real === null || real === this.#self) return null;
    const said = await this.#system.capture(real, ["--version"], { [EngineLocator.PROBE]: "1" });
    const version = /^vibey-engine (\d+\.\d+\.\d+)/.exec(said.stdout)?.[1];
    return said.code === 0 && version !== undefined ? { path: real, version } : null;
  }
}
