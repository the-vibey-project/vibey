import { readFileSync } from "node:fs";
import { request as http } from "node:http";
import { request as https } from "node:https";
import { HubError } from "../errors/hub-error.js";
import { VibeyError } from "../errors/vibey-error.js";
import type { CallOptions } from "./call-options.js";
import { type CoveredOperation, Operations } from "./operations.js";
import type { TokenFileInterface } from "./interfaces/token-file-interface.js";
import type { TransportInterface } from "./interfaces/transport-interface.js";

/** Calls the hub on this computer's loopback: no proxy, no redirect, its certificate alone. */
export class Transport implements TransportInterface {
  static readonly #LIMIT = 32 * 1024 * 1024;

  readonly #base: URL;
  readonly #token: TokenFileInterface;
  readonly #certificate: string | null;
  readonly #timeout: number;

  constructor(url: string, token: TokenFileInterface, certificate: string | null, timeout = 120_000) {
    const base = new URL(url);
    if (!/^(127\.\d+\.\d+\.\d+|\[::1\])$/.test(base.hostname) || !/^https?:$/.test(base.protocol)) {
      throw new VibeyError("the hub is not on this computer's loopback; nothing was sent", 78);
    }
    this.#base = base;
    this.#token = token;
    this.#certificate = certificate;
    this.#timeout = timeout;
  }

  async call<T>(operation: CoveredOperation, options: CallOptions = {}): Promise<T> {
    const { method, path } = Operations.covered[operation];
    const url = new URL(this.#base);
    url.pathname = path.replace(/\{(\w+)\}/g, (_, name: string) => {
      const value = options.path?.[name];
      // `.` and `..` would be resolved away and reach another operation.
      if (!value || value === "." || value === "..") {
        throw new VibeyError(`${name} is missing or not usable for ${operation}`);
      }
      return encodeURIComponent(value);
    });
    for (const [name, value] of Object.entries(options.query ?? {})) {
      if (value !== undefined) url.searchParams.set(name, String(value));
    }
    const attempts = method === "GET" || options.repeatable ? 3 : 1;
    for (let attempt = 1; ; attempt += 1) {
      try {
        return (await this.#send(method, url, options.body)) as T;
      } catch (error) {
        if (!(error instanceof HubError && error.status === 0) || attempt >= attempts) throw error;
      }
    }
  }

  #send(method: string, url: URL, body: unknown): Promise<unknown> {
    const payload = body === undefined ? undefined : Buffer.from(JSON.stringify(body));
    const headers: Record<string, string> = { authorization: `Bearer ${this.#token.read()}` };
    if (payload !== undefined) {
      headers["content-type"] = "application/json";
      headers["content-length"] = String(payload.length);
    }
    const tls = url.protocol === "https:";
    const ca = tls && this.#certificate !== null ? { ca: readFileSync(this.#certificate) } : {};
    return new Promise((resolve, reject) => {
      // `agent: false`: a fresh direct connection, which no proxy setting can redirect.
      const call = (tls ? https : http)(url, { method, headers, agent: false, ...ca }, (response) => {
        const chunks: Buffer[] = [];
        let size = 0;
        response.on("data", (chunk: Buffer) => {
          size += chunk.length;
          if (size > Transport.#LIMIT) call.destroy(new Error("the answer is too large"));
          else chunks.push(chunk);
        });
        response.on("error", (error) => reject(new HubError(0, this.#reason(error))));
        response.on("end", () => {
          const status = response.statusCode ?? 0;
          let document: unknown;
          try {
            const text = Buffer.concat(chunks).toString("utf8");
            document = text ? JSON.parse(text) : null;
          } catch {
            document = null;
          }
          if (status >= 200 && status < 300 && document !== null) return resolve(document);
          const detail = (document as { detail?: unknown } | null)?.detail;
          reject(new HubError(status, typeof detail === "string" ? detail : "no readable answer"));
        });
      });
      call.setTimeout(this.#timeout, () => call.destroy(new Error("timed out")));
      call.on("error", (error) => reject(new HubError(0, this.#reason(error))));
      call.end(payload);
    });
  }

  /** The error's code or own words; never anything that carries a header. */
  #reason(error: Error & { code?: string }): string {
    return error.code ?? error.message;
  }
}
