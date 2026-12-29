export interface LauncherInterface {
  /** Runs the command line and resolves to the exit code. */
  run(args: readonly string[]): Promise<number>;
}
