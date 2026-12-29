import { VibeyError } from "./vibey-error.js";

/** A gate whose answer spends money: only the person at the computer answers it. */
export class SpendNeedsHost extends VibeyError {
  readonly gateId: string;
  readonly command: string;

  constructor(gateId: string) {
    const command = `vibey answer ${gateId}`;
    super(`this gate spends money, so it is answered on the host: ${command}`, 3);
    this.gateId = gateId;
    this.command = command;
  }
}
