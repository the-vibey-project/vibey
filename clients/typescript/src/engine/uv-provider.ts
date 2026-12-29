import { createHash } from "node:crypto";
import { chmod, mkdir, mkdtemp, rename, rm, writeFile } from "node:fs/promises";
import { delimiter, join } from "node:path";
import { VibeyError } from "../errors/vibey-error.js";
import type { UvProviderInterface } from "./interfaces/uv-provider-interface.js";
import type { SystemInterface } from "./interfaces/system-interface.js";
import { UvRelease } from "./uv-release.js";

/** A uv to install the engine with: the machine's own, else the pinned, checked download. */
export class UvProvider implements UvProviderInterface {
  readonly #system: SystemInterface;
  readonly #sha256: Readonly<Record<string, string>>;

  constructor(system: SystemInterface, sha256: Readonly<Record<string, string>> = UvRelease.sha256) {
    this.#system = system;
    this.#sha256 = sha256;
  }

  find(): string | null {
    for (const directory of (this.#system.env["PATH"] ?? "").split(delimiter).filter(Boolean)) {
      const found = this.#system.executable(join(directory, "uv"));
      if (found !== null) return found;
    }
    return this.#system.executable(this.#cached());
  }

  target(): string {
    const cpu = { arm64: "aarch64", x64: "x86_64" }[this.#system.arch];
    const os =
      this.#system.platform === "darwin"
        ? "apple-darwin"
        : this.#system.platform === "linux"
          ? `unknown-linux-${this.#system.musl ? "musl" : "gnu"}`
          : undefined;
    if (cpu === undefined || os === undefined) {
      throw new VibeyError(`vibey does not run on ${this.#system.platform}/${this.#system.arch}`, 78);
    }
    return `${cpu}-${os}`;
  }

  async download(): Promise<string> {
    const target = this.target();
    const expected = this.#sha256[target];
    const url = UvRelease.url.replace("{version}", UvRelease.version).replace("{target}", target);
    this.#system.say(`downloading uv ${UvRelease.version} from ${url}`);
    const archive = await this.#system.download(url);
    const actual = createHash("sha256").update(archive).digest("hex");
    if (expected === undefined || actual !== expected) {
      throw new VibeyError(`the uv download does not match its pinned checksum; nothing was run`, 78);
    }
    const destination = this.#cached();
    await mkdir(this.#directory(), { recursive: true, mode: 0o700 });
    const scratch = await mkdtemp(join(this.#directory(), "unpack-"));
    try {
      const file = join(scratch, "uv.tar.gz");
      await writeFile(file, archive, { mode: 0o600 });
      const unpacked = await this.#system.capture("tar", ["-xzf", file, "-C", scratch]);
      if (unpacked.code !== 0) throw new VibeyError(`could not unpack uv: ${unpacked.stderr.trim()}`);
      await rename(join(scratch, `uv-${target}`, "uv"), destination);
      await chmod(destination, 0o755);
    } finally {
      await rm(scratch, { recursive: true, force: true });
    }
    return destination;
  }

  #directory(): string {
    const cache = this.#system.env["XDG_CACHE_HOME"] || join(this.#system.home, ".cache");
    return join(cache, "vibey-engine", `uv-${UvRelease.version}`);
  }

  #cached(): string {
    return join(this.#directory(), "uv");
  }
}
