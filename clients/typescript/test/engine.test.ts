import assert from "node:assert/strict";
import { test } from "node:test";
import { EngineInstaller } from "../src/engine/engine-installer.js";
import { EngineLocator } from "../src/engine/engine-locator.js";
import { UvProvider } from "../src/engine/uv-provider.js";
import { FakeSystem } from "./fake-system.js";
import { Repository } from "./repository.js";

const build = (system: FakeSystem, self: string | null = "/self") => {
  const uv = new UvProvider(system);
  const locator = new EngineLocator(system, uv, self);
  return { uv, locator, installer: new EngineInstaller(system, uv, locator, "1.2.0") };
};

test("the locator skips this launcher and anything that is not an engine", async () => {
  const system = new FakeSystem();
  system.files = { "/a/vibey": "/self", "/b/vibey": "/b/vibey" };
  system.versions = { "/self": "9.9.9", "/b/vibey": "1.2.0" };
  assert.deepEqual(await build(system).locator.find(), { path: "/b/vibey", version: "1.2.0" });
});

test("VIBEY_ENGINE_BIN naming this launcher is refused, not looped on", async () => {
  const system = new FakeSystem();
  system.env["VIBEY_ENGINE_BIN"] = "/a/vibey";
  system.files = { "/a/vibey": "/self" };
  await assert.rejects(build(system).locator.find(), /not a vibey engine/);
});

test("nothing is installed or downloaded without consent", async () => {
  const system = new FakeSystem();
  await assert.rejects(build(system).installer.ensure(), /VIBEY_ENGINE_INSTALL=yes/);
  assert.equal(system.inherited.length, 0);
});

test("consent installs the pinned engine with the machine's uv", async () => {
  const system = new FakeSystem();
  system.env["VIBEY_ENGINE_INSTALL"] = "yes";
  system.files = { "/a/uv": "/a/uv" };
  system.onInherit = () => {
    system.files["/tools/vibey"] = "/tools/vibey";
    system.versions["/tools/vibey"] = "1.2.0";
  };
  assert.equal((await build(system).installer.ensure()).path, "/tools/vibey");
  assert.deepEqual(system.inherited, [["/a/uv", "tool", "install", "--reinstall", "vibey-engine[hub]==1.2.0"]]);
});

test("an older engine is never upgraded silently", async () => {
  const system = new FakeSystem();
  system.files = { "/a/vibey": "/a/vibey" };
  system.versions = { "/a/vibey": "1.1.0" };
  assert.equal((await build(system).installer.ensure()).path, "/a/vibey");
  assert.equal(system.inherited.length, 0);
  assert.match(system.said.join(), /expects 1\.2\.0/);
});

test("versions compare as the shared cases say", () => {
  const shared = Repository.json<{ wanted: string; cases: { found: string; older: boolean }[] }>(
    "clients/shared/cases/versions.json",
  );
  const system = new FakeSystem();
  const uv = new UvProvider(system);
  const installer = new EngineInstaller(system, uv, new EngineLocator(system, uv, null), shared.wanted);
  for (const { found, older } of shared.cases) assert.equal(installer.older(found), older, found);
});

test("a uv download that does not match its checksum is refused and nothing runs", async () => {
  const system = new FakeSystem();
  system.payload = new TextEncoder().encode("not uv");
  await assert.rejects(new UvProvider(system).download(), /checksum/);
  assert.equal(system.inherited.length, 0);
});

test("the uv target follows the machine, and Windows is refused", () => {
  const system = new FakeSystem();
  assert.equal(new UvProvider(system).target(), "x86_64-unknown-linux-gnu");
  system.musl = true;
  system.arch = "arm64";
  assert.equal(new UvProvider(system).target(), "aarch64-unknown-linux-musl");
  system.platform = "darwin";
  assert.equal(new UvProvider(system).target(), "aarch64-apple-darwin");
  system.platform = "win32";
  assert.throws(() => new UvProvider(system).target(), /does not run/);
});
