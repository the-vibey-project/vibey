import { closeSync, constants, fstatSync, openSync, readFileSync } from "node:fs";
import { VibeyError } from "../errors/vibey-error.js";
import type { TokenFileInterface } from "./interfaces/token-file-interface.js";

/** The agent token, read from its file on every call and never kept or printed. */
export class TokenFile implements TokenFileInterface {
  readonly path: string;

  constructor(path: string) {
    this.path = path;
  }

  read(): string {
    let fd: number;
    try {
      fd = openSync(this.path, constants.O_RDONLY | constants.O_NOFOLLOW | constants.O_NONBLOCK);
    } catch {
      throw new VibeyError(`the agent token cannot be opened: ${this.path}`, 78);
    }
    try {
      const stat = fstatSync(fd);
      const uid = process.getuid?.();
      if (!stat.isFile() || stat.uid !== uid || (stat.mode & 0o077) !== 0 || stat.size > 4096) {
        throw new VibeyError(`the agent token is not an owner-only regular file: ${this.path}`, 78);
      }
      const token = readFileSync(fd, "utf8").trim();
      if (!/^[\x21-\x7e]+$/.test(token)) throw new VibeyError(`no usable token in ${this.path}`, 78);
      return token;
    } finally {
      closeSync(fd);
    }
  }
}
