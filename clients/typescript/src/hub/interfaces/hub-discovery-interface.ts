export interface HubAddress {
  readonly url: string;
  readonly certificate: string | null;
  readonly agentTokenFile: string;
}

export interface HubDiscoveryInterface {
  find(startHub: boolean): Promise<HubAddress>;
}
