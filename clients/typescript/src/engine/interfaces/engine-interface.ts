import type { CaptureResult } from "./system-interface.js";

export interface EngineInterface {
  path(): Promise<string>;
  run(args: readonly string[]): Promise<CaptureResult>;
  hand(args: readonly string[]): Promise<number>;
}
