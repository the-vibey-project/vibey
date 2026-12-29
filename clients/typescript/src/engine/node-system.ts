import { execFile, spawn } from "node:child_process";
import { accessSync, constants, realpathSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { createInterface } from "node:readline/promises";
import { VibeyError } from "../errors/vibey-error.js";
import type { CaptureResult, SystemInterface } from "./interfaces/system-interface.js";

export class NodeSystem implements SystemInterface {
  readonly env = process.env;
  readonly platform: string = process.platform;
  readonly arch: string = process.arch;
  readonly home = homedir();
  readonly interactive = Boolean(process.stdin.isTTY && process.stderr.isTTY);

  get musl(): boolean {
    if (process.platform !== "linux") return false;
    const report = process.report.getReport() as { header?: { glibcVersionRuntime?: string } };
    return !report.header?.glibcVersionRuntime;
  }

  executable(path: string): string | null {
    try {
      accessSync(path, constants.X_OK);
      const real = realpathSync(path);
      return statSync(real).isFile() ? real : null;
    } catch {
      return null;
    }
  }

  capture(command: string, args: readonly string[], env: Record<string, string> = {}): Promise<CaptureResult> {
    return new Promise((resolve) => {
      execFile(
        command,
        [...args],
        { env: { ...process.env, ...env }, maxBuffer: 32 * 1024 * 1024 },
        (error, stdout, stderr) => {
          const code = error === null ? 0 : typeof error.code === "number" ? error.code : 127;
          resolve({ code, stdout, stderr });
        },
      );
    });
  }

  inherit(command: string, args: readonly string[]): Promise<number> {
    return new Promise((resolve, reject) => {
      const child = spawn(command, [...args], { stdio: "inherit" });
      const forwarded: NodeJS.Signals[] = ["SIGINT", "SIGTERM", "SIGHUP"];
      const handlers = forwarded.map((signal) => {
        // A terminal already sends Ctrl-C to the child, so passing it on would send it twice.
        const handler = (): void => {
          if (!(signal === "SIGINT" && this.interactive)) child.kill(signal);
        };
        process.on(signal, handler);
        return [signal, handler] as const;
      });
      const done = (): void => handlers.forEach(([signal, handler]) => process.off(signal, handler));
      child.on("error", (error) => {
        done();
        reject(new VibeyError(`could not run ${command}: ${error.message}`, 127));
      });
      child.on("exit", (code, signal) => {
        done();
        // vibey's exit codes carry meaning (3, 75, 78, 130), so they are passed on unchanged.
        if (signal !== null) process.kill(process.pid, signal);
        resolve(code ?? 1);
      });
    });
  }

  async confirm(question: string): Promise<boolean> {
    const reader = createInterface({ input: process.stdin, output: process.stderr });
    try {
      return /^y(es)?$/i.test((await reader.question(`${question} [y/N] `)).trim());
    } finally {
      reader.close();
    }
  }

  say(line: string): void {
    process.stderr.write(`${line}\n`);
  }

  async download(url: string): Promise<Uint8Array> {
    const response = await fetch(url, { redirect: "follow" });
    if (!response.ok) throw new VibeyError(`download failed (HTTP ${response.status}): ${url}`);
    return new Uint8Array(await response.arrayBuffer());
  }
}
