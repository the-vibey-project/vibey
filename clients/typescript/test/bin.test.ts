import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { fileURLToPath } from "node:url";

const bin = fileURLToPath(new URL("../src/bin/vibey.js", import.meta.url));
const folder = mkdtempSync(join(tmpdir(), "vibey-bin-"));
after(() => rmSync(folder, { recursive: true, force: true }));
const engine = join(folder, "vibey");
writeFileSync(engine, '#!/bin/sh\n[ "$1" = "--version" ] && { echo "vibey-engine 99.0.0"; exit 0; }\necho "args:$*"; exit 75\n');
chmodSync(engine, 0o755);

const run = (env: Record<string, string>) =>
  spawnSync(process.execPath, [bin, "new", "x y"], { encoding: "utf8", env: { PATH: folder, HOME: folder, ...env } });

test("the command hands arguments and the exit code through", () => {
  const result = run({});
  assert.equal(result.stdout, "args:new x y\n");
  assert.equal(result.status, 75);
});

test("a probed launcher says nothing and exits at once", () => {
  const result = run({ VIBEY_LAUNCHER_PROBE: "1" });
  assert.equal(result.status, 1);
  assert.equal(result.stdout, "");
});

test("with no engine and no consent it exits 78 and says what to run", () => {
  const result = run({ PATH: join(folder, "none") });
  assert.equal(result.status, 78);
  assert.match(result.stderr, /uv tool install/);
});
