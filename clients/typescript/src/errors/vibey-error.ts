/** Every error this package raises on purpose. `exitCode` is what the command exits with. */
export class VibeyError extends Error {
  readonly exitCode: number;

  constructor(message: string, exitCode = 1) {
    super(message);
    this.name = new.target.name;
    this.exitCode = exitCode;
  }
}
