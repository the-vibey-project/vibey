import { realpathSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { VibeyError } from "../errors/vibey-error.js";
import { Engine } from "./engine.js";
import { EngineLocator } from "./engine-locator.js";
import type { EngineInterface } from "./interfaces/engine-interface.js";
import type { LauncherInterface } from "./interfaces/launcher-interface.js";
import { NodeSystem } from "./node-system.js";

/** The `vibey` command: finds or installs the engine and hands the terminal to it. */
export class Launcher implements LauncherInterface {
  readonly #engine: EngineInterface;

  constructor(engine: EngineInterface) {
    this.#engine = engine;
  }

  async run(args: readonly string[]): Promise<number> {
    try {
      return await this.#engine.hand(args);
    } catch (error) {
      if (!(error instanceof VibeyError)) throw error;
      process.stderr.write(`vibey: ${error.message}\n`);
      return error.exitCode;
    }
  }

  /** The console-script target; `entry` is the script's own URL. */
  static async main(entry: string): Promise<number> {
    // Another launcher is asking whether this is an engine: it is not.
    if (process.env[EngineLocator.PROBE]) return 1;
    const engine = new Engine(new NodeSystem(), realpathSync(fileURLToPath(entry)));
    return new Launcher(engine).run(process.argv.slice(2));
  }
}
