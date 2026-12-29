export interface UvProviderInterface {
  /** The machine's own uv, else the one downloaded before, else null. */
  find(): string | null;
  target(): string;
  download(): Promise<string>;
}
