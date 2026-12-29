import type { FoundEngine } from "./engine-locator-interface.js";

export interface EngineInstallerInterface {
  command(): string;
  consented(question: string): Promise<boolean>;
  install(): Promise<FoundEngine>;
  ensure(): Promise<FoundEngine>;
  older(version: string): boolean;
}
