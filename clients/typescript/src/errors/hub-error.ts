import { VibeyError } from "./vibey-error.js";

/** The hub refused a call, or did not answer it (`status` 0). */
export class HubError extends VibeyError {
  readonly status: number;
  readonly detail: string;

  constructor(status: number, detail: string) {
    super(status === 0 ? `the hub did not answer: ${detail}` : `the hub refused (HTTP ${status}): ${detail}`);
    this.status = status;
    this.detail = detail;
  }
}
