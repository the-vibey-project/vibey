export interface CallOptions {
  readonly path?: Readonly<Record<string, string>>;
  readonly query?: Readonly<Record<string, string | number | undefined>>;
  readonly body?: unknown;
  /** True only when sending the same call twice does the work once. */
  readonly repeatable?: boolean;
}
