import { VibeyError } from "../errors/vibey-error.js";
import type { EngineInstallerInterface } from "./interfaces/engine-installer-interface.js";
import type { EngineLocatorInterface, FoundEngine } from "./interfaces/engine-locator-interface.js";
import type { SystemInterface } from "./interfaces/system-interface.js";
import type { UvProviderInterface } from "./interfaces/uv-provider-interface.js";

/** Installs the pinned engine with uv, only after the person says yes. */
export class EngineInstaller implements EngineInstallerInterface {
  readonly #system: SystemInterface;
  readonly #uv: UvProviderInterface;
  readonly #locator: EngineLocatorInterface;
  readonly #version: string;

  constructor(system: SystemInterface, uv: UvProviderInterface, locator: EngineLocatorInterface, version: string) {
    this.#system = system;
    this.#uv = uv;
    this.#locator = locator;
    this.#version = version;
  }

  command(): string {
    return `uv tool install 'vibey-engine[hub]==${this.#version}'`;
  }

  async consented(question: string): Promise<boolean> {
    if (this.#system.env["VIBEY_ENGINE_INSTALL"] === "yes") return true;
    return this.#system.interactive && (await this.#system.confirm(question));
  }

  async install(): Promise<FoundEngine> {
    const uv = this.#uv.find() ?? (await this.#uv.download());
    const code = await this.#system.inherit(uv, [
      "tool",
      "install",
      "--reinstall",
      `vibey-engine[hub]==${this.#version}`,
    ]);
    if (code !== 0) throw new VibeyError(`uv could not install the engine (exit ${code})`, code);
    const found = await this.#locator.installed();
    if (found === null) throw new VibeyError("the engine was installed but cannot be found", 78);
    return found;
  }

  /** The engine to run: what is there, else a consented install. */
  async ensure(): Promise<FoundEngine> {
    const found = await this.#locator.find();
    if (found === null) {
      if (!(await this.consented(`vibey's engine is not installed. Run: ${this.command()} ?`))) {
        throw new VibeyError(
          `vibey's engine is not installed. Run: ${this.command()} (or set VIBEY_ENGINE_INSTALL=yes)`,
          78,
        );
      }
      return this.install();
    }
    if (!this.older(found.version) || this.#system.env["VIBEY_ENGINE_BIN"]) return found;
    if (await this.consented(`vibey ${found.version} is older than ${this.#version}. Run: ${this.command()} ?`)) {
      return this.install();
    }
    this.#system.say(`using vibey ${found.version}; this package expects ${this.#version} or newer`);
    return found;
  }

  older(version: string): boolean {
    const have = version.split(".").map(Number);
    const want = this.#version.split(".").map(Number);
    for (let index = 0; index < 3; index += 1) {
      const difference = (have[index] ?? 0) - (want[index] ?? 0);
      if (difference !== 0) return difference < 0;
    }
    return false;
  }
}
