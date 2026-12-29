/** Everything the launcher asks of the machine, so a test can answer instead. */
export interface SystemInterface {
  readonly env: Readonly<Record<string, string | undefined>>;
  readonly platform: string;
  readonly arch: string;
  readonly musl: boolean;
  readonly home: string;
  readonly interactive: boolean;
  /** The real path of an executable file, or null. */
  executable(path: string): string | null;
  capture(command: string, args: readonly string[], env?: Record<string, string>): Promise<CaptureResult>;
  /** Runs with this process's own input and output; resolves to the exit code. */
  inherit(command: string, args: readonly string[]): Promise<number>;
  confirm(question: string): Promise<boolean>;
  say(line: string): void;
  download(url: string): Promise<Uint8Array>;
}

export interface CaptureResult {
  readonly code: number;
  readonly stdout: string;
  readonly stderr: string;
}
