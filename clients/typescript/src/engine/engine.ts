import { PackageVersion } from "../version.js";
import { EngineInstaller } from "./engine-installer.js";
import { EngineLocator } from "./engine-locator.js";
import type { EngineInstallerInterface } from "./interfaces/engine-installer-interface.js";
import type { EngineInterface } from "./interfaces/engine-interface.js";
import { NodeSystem } from "./node-system.js";
import type { CaptureResult, SystemInterface } from "./interfaces/system-interface.js";
import { UvProvider } from "./uv-provider.js";

/** The installed Python engine, for the commands the hub's API does not carry. */
export class Engine implements EngineInterface {
  readonly #system: SystemInterface;
  readonly #installer: EngineInstallerInterface;
  #path: string | null = null;

  constructor(system: SystemInterface = new NodeSystem(), self: string | null = null) {
    const uv = new UvProvider(system);
    this.#system = system;
    this.#installer = new EngineInstaller(system, uv, new EngineLocator(system, uv, self), PackageVersion.current());
  }

  async path(): Promise<string> {
    this.#path ??= (await this.#installer.ensure()).path;
    return this.#path;
  }

  /** Runs `vibey <args>` and returns what it said. */
  async run(args: readonly string[]): Promise<CaptureResult> {
    return this.#system.capture(await this.path(), args);
  }

  /** Hands this process's terminal to `vibey <args>`. */
  async hand(args: readonly string[]): Promise<number> {
    return this.#system.inherit(await this.path(), args);
  }
}
