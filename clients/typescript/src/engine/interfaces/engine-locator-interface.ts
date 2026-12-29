export interface FoundEngine {
  readonly path: string;
  readonly version: string;
}

export interface EngineLocatorInterface {
  find(): Promise<FoundEngine | null>;
  installed(): Promise<FoundEngine | null>;
  probe(path: string): Promise<FoundEngine | null>;
}
