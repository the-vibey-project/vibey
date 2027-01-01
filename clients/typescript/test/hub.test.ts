import assert from "node:assert/strict";
import { chmodSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, test } from "node:test";
import { Gate } from "../src/api/gate.js";
import { Project } from "../src/api/project.js";
import { Projects } from "../src/api/projects.js";
import type { GateSummary } from "../src/api/types.js";
import { HubError } from "../src/errors/hub-error.js";
import { SpendNeedsHost } from "../src/errors/spend-needs-host.js";
import { HubDiscovery } from "../src/hub/hub-discovery.js";
import { TokenFile } from "../src/hub/token-file.js";
import { Transport } from "../src/hub/transport.js";
import { Repository } from "./repository.js";

const folder = mkdtempSync(join(tmpdir(), "vibey-client-"));
after(() => rmSync(folder, { recursive: true, force: true }));
const tokenPath = join(folder, "agent.token");
const made = ["not", "a", "real", "one"].join("-");
writeFileSync(tokenPath, `${made}\n`, { mode: 0o600 });
const token = new TokenFile(tokenPath);

const serve = async (handle: (request: IncomingMessage, response: ServerResponse, body: string) => void) => {
  const server = createServer((request, response) => {
    let body = "";
    request.on("data", (chunk) => (body += chunk));
    request.on("end", () => handle(request, response, body));
  });
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  after(() => server.close());
  return new Transport(`http://127.0.0.1:${(server.address() as AddressInfo).port}`, token, null, 2000);
};
const reply = (response: ServerResponse, status: number, document: unknown): void => {
  response.writeHead(status, { "content-type": "application/json" });
  response.end(JSON.stringify(document));
};
const summary = (kind: string, options: string[] = []): GateSummary => ({
  gate_id: "g1", kind, options, answer_with: "", default_answer: null, job_id: null,
  project_id: "p", project_name: "n", prompt: "?", raised_at: "", timeout_at: null,
});

test("a token others can read, or a link to one, is refused", () => {
  const open = join(folder, "open.token");
  writeFileSync(open, "x", { mode: 0o600 });
  chmodSync(open, 0o644);
  assert.throws(() => new TokenFile(open).read(), /owner-only/);
  const link = join(folder, "link.token");
  symlinkSync(tokenPath, link);
  assert.throws(() => new TokenFile(link).read(), /cannot be opened/);
});

test("only a loopback literal is ever called", () => {
  for (const url of ["http://localhost:1", "http://10.0.0.1:1", "http://evil.example:1", "http://127.0.0.1.nip.io:1"]) {
    assert.throws(() => new Transport(url, token, null), /loopback/, url);
  }
});

test("a call presents the token and errors never carry it", async () => {
  let seen = "";
  const transport = await serve((request, response) => {
    seen = request.headers.authorization ?? "";
    reply(response, 409, { detail: "already answered" });
  });
  await assert.rejects(transport.call("list_projects"), (error: unknown) => {
    assert.ok(error instanceof HubError && error.status === 409);
    assert.ok(!String(error.stack).includes(made));
    return true;
  });
  assert.equal(seen, `Bearer ${made}`);
});

test("a redirect is not followed", async () => {
  let calls = 0;
  const transport = await serve((_, response) => {
    calls += 1;
    response.writeHead(302, { location: "http://evil.example/" });
    response.end();
  });
  await assert.rejects(transport.call("list_projects"), HubError);
  assert.equal(calls, 1);
});

test("a dropped read is retried and a dropped write is not", async () => {
  let calls = 0;
  const transport = await serve((request) => {
    calls += 1;
    request.socket.destroy();
  });
  await assert.rejects(transport.call("list_projects"), HubError);
  assert.equal(calls, 3);
  calls = 0;
  await assert.rejects(transport.call("start_work", { path: { project_id: "p" } }), HubError);
  assert.equal(calls, 1);
});

test("events follow the seq cursor with nothing lost or repeated", async () => {
  const asked: string[] = [];
  const transport = await serve((request, response) => {
    const seq = Number(new URL(request.url ?? "", "http://x").searchParams.get("seq"));
    asked.push(String(seq));
    const events = [1, 2, 3].filter((n) => n > seq).slice(0, 2).map((n) => ({ seq: n }));
    reply(response, 200, { events, last_seq: 3, project_id: "p" });
  });
  const got: number[] = [];
  for await (const event of new Project(transport, "p").events({ follow: false })) got.push(event.seq);
  assert.deepEqual(got, [1, 2, 3]);
  assert.deepEqual(asked, ["0", "2", "3"]);
});

test("an answer retries with the same request id, and a spending 403 names the host command", async () => {
  const ids: string[] = [];
  const transport = await serve((request, response, body) => {
    ids.push((JSON.parse(body) as { request_id: string }).request_id);
    if (ids.length === 1) request.socket.destroy();
    else reply(response, 403, { detail: "no" });
  });
  await assert.rejects(new Gate(transport, summary("budget_exhausted")).answer({ a: 1 }), (error: unknown) => {
    assert.ok(error instanceof SpendNeedsHost);
    assert.equal(error.command, "vibey answer g1");
    return true;
  });
  assert.equal(ids.length, 2);
  assert.equal(ids[0], ids[1]);
});

test("spending gates match the shared cases", async () => {
  const cases = Repository.json<{ kind: string; options: string[]; spends: boolean }[]>(
    "clients/shared/cases/spending-gates.json",
  );
  const transport = await serve((_, response) => reply(response, 200, {}));
  for (const { kind, options, spends } of cases) {
    assert.equal(new Gate(transport, summary(kind, options)).spends, spends, kind);
  }
});

test("discovery follows the shared cases", async () => {
  const cases = Repository.json<{ name: string; exit: number; status: object; ok: boolean }[]>(
    "clients/shared/cases/discovery.json",
  );
  for (const { name, exit, status, ok } of cases) {
    const discovery = new HubDiscovery({
      run: async () => ({ code: exit, stdout: JSON.stringify(status), stderr: "" }),
    });
    if (ok) assert.ok((await discovery.find(false)).url, name);
    else await assert.rejects(discovery.find(false), name);
  }
});

test("a path value cannot leave its place", async () => {
  let calls = 0;
  const transport = await serve((_, response) => {
    calls += 1;
    reply(response, 200, {});
  });
  for (const value of Repository.json<string[]>("clients/shared/cases/refused-path-values.json")) {
    await assert.rejects(transport.call("get_budget", { path: { project_id: value } }), /project_id/, value);
  }
  assert.equal(calls, 0);
});

test("a project is created from a name and an intake alone, as the README shows", async () => {
  let sent: unknown;
  const transport = await serve((_request, response, body) => {
    sent = JSON.parse(body);
    reply(response, 201, { project_id: "p1", name: "greeter", outcome: "design job j" });
  });
  const project = await new Projects(transport).create({ name: "greeter", intake: "A CLI that greets." });
  assert.equal(project.id, "p1");
  assert.deepEqual(sent, { name: "greeter", intake: "A CLI that greets." });
});
