import type { CallOptions } from "../call-options.js";
import type { CoveredOperation } from "../operations.js";

export interface TransportInterface {
  call<T>(operation: CoveredOperation, options?: CallOptions): Promise<T>;
}
