import { readFileSync } from "node:fs";

/** Files of the repository, read from a test compiled into `build/test/`. */
export class Repository {
  static text(path: string): string {
    return readFileSync(new URL(`../../../../${path}`, import.meta.url), "utf8");
  }

  static json<T>(path: string): T {
    return JSON.parse(Repository.text(path)) as T;
  }
}
