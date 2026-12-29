import { createRequire } from "node:module";

/** This package's version, which is the version of the engine it installs. */
export class PackageVersion {
  static current(): string {
    const require = createRequire(import.meta.url);
    for (const path of ["../package.json", "../../package.json"]) {
      try {
        return (require(path) as { version: string }).version;
      } catch {
        continue;
      }
    }
    throw new Error("vibey-engine: package.json not found");
  }
}
