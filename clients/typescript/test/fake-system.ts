import type { CaptureResult, SystemInterface } from "../src/engine/interfaces/system-interface.js";

export class FakeSystem implements SystemInterface {
  env: Record<string, string | undefined> = { PATH: "/a:/b" };
  platform = "linux";
  arch = "x64";
  musl = false;
  home = "/home/u";
  interactive = false;
  answer = false;
  files: Record<string, string> = {};
  versions: Record<string, string> = {};
  toolBin = "/tools";
  inherited: string[][] = [];
  said: string[] = [];
  payload = new Uint8Array();
  onInherit: () => void = () => {};

  executable(path: string): string | null {
    return this.files[path] ?? null;
  }

  async capture(command: string, args: readonly string[]): Promise<CaptureResult> {
    if (args[0] === "tool") return { code: 0, stdout: `${this.toolBin}\n`, stderr: "" };
    const version = this.versions[command];
    return version === undefined
      ? { code: 1, stdout: "", stderr: "" }
      : { code: 0, stdout: `vibey-engine ${version}\n`, stderr: "" };
  }

  async inherit(command: string, args: readonly string[]): Promise<number> {
    this.inherited.push([command, ...args]);
    this.onInherit();
    return 0;
  }

  async confirm(): Promise<boolean> {
    return this.answer;
  }

  say(line: string): void {
    this.said.push(line);
  }

  async download(): Promise<Uint8Array> {
    return this.payload;
  }
}
