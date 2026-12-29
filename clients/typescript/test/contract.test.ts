import assert from "node:assert/strict";
import { test } from "node:test";
import { UvRelease } from "../src/engine/uv-release.js";
import { Operations } from "../src/hub/operations.js";
import { Repository } from "./repository.js";

interface Contract {
  paths: Record<string, Record<string, { operationId: string }>>;
}

test("every hub operation is covered or declared excluded, with the contract's method and path", () => {
  const contract = Repository.json<Contract>("docs/reference/hub-api.json");
  const covered: Record<string, { method: string; path: string }> = Operations.covered;
  const excluded: Record<string, string> = Operations.excluded as Record<string, string>;
  const seen = new Set<string>();
  for (const [path, methods] of Object.entries(contract.paths)) {
    for (const [method, { operationId }] of Object.entries(methods)) {
      seen.add(operationId);
      const mine = covered[operationId];
      if (mine) assert.deepEqual(mine, { method: method.toUpperCase(), path }, operationId);
      else assert.ok(excluded[operationId], `${operationId} is neither covered nor excluded`);
    }
  }
  for (const name of [...Object.keys(covered), ...Object.keys(excluded)]) assert.ok(seen.has(name), name);
});

test("the pinned uv is the shared one", () => {
  const text = Repository.text("clients/shared/uv.toml");
  assert.ok(text.includes(`version = "${UvRelease.version}"`));
  const shared = Object.fromEntries([...text.matchAll(/^([\w-]+) = "([0-9a-f]{64})"$/gm)].map((m) => [m[1], m[2]]));
  assert.deepEqual(UvRelease.sha256, shared);
});
