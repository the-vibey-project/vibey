# vibey-engine for C and C++

Build on [vibey](https://the-vibey-project.github.io/vibey/) from C99 or C++17. This is a client of
vibey's local hub, compiled from the [Rust crate](https://github.com/the-vibey-project/vibey/tree/develop/clients/rust),
so you need no Rust to use it. It holds no engine logic: the engine is the Python package of the
same version, which it installs with [uv](https://docs.astral.sh/uv/) after asking.

> Attached to every vibey release after 1.1.0. For 1.1.0 or older, build it from a clone, as
> [the guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-c-and-cpp.md) shows.

## What you still need

- **PostgreSQL 14 or newer.** vibey's queue lives there.
- **An engine CLI**, by default [Claude Code](https://claude.com/claude-code), signed in.
- **macOS or Linux**, on arm64 or x86_64.

## Get it

Each GitHub release carries `vibey-c-<version>-<macos|linux>-<arm64|x86_64>.tar.gz`. Unpack it and
point CMake at the folder with `-DCMAKE_PREFIX_PATH=<folder>`:

```cmake
find_package(vibey 1 CONFIG REQUIRED)
target_link_libraries(app PRIVATE vibey::vibey)   # or vibey::static
```

`pkg-config --cflags --libs vibey` works too, with `PKG_CONFIG_PATH=<folder>/lib/pkgconfig`.

The release also carries a vcpkg port and a Conan 2 recipe for the same archives:

```bash
vcpkg install vibey-engine --overlay-ports=<recipes>/vcpkg
```

```bash
conan create <recipes>/conan
```

## C++

```cpp
#include <vibey/vibey.hpp>
#include <iostream>

int main() {
  auto client = vibey::Client::connect(/*start_hub=*/true);
  std::cout << client.call("list_projects") << "\n";
  try {
    client.answer_gate("<gate id>", R"({"accept_defaults": true})"); // a design interview
  } catch (const vibey::Error &error) {
    if (error.status() != VIBEY_ERROR_SPEND_NEEDS_HOST) throw;
    std::cout << "Run this on the computer: " << error.command() << "\n";
  }
}
```

## C

```c
#include <vibey/vibey.h>
#include <stdio.h>

int main(void) {
  vibey_client *client = NULL;
  vibey_error *error = NULL;
  char *projects = NULL;
  if (vibey_connect(true, &client, &error) == VIBEY_OK &&
      vibey_call(client, "list_projects", NULL, &projects, &error) == VIBEY_OK) {
    puts(projects);
  } else {
    fprintf(stderr, "%s\n", vibey_error_message(error));
  }
  vibey_string_free(projects);
  vibey_error_free(error);
  vibey_client_free(client);
}
```

Data is the hub's own JSON, as text, for the JSON library you already use.
[`hub-api.json`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/hub-api.json)
lists every operation and its fields.
[The guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-c-and-cpp.md) goes step by step, and lists the answer each gate takes. [`vibey.h`](include/vibey/vibey.h) says who frees what.

## What it can and cannot do

It presents the hub's agent token. It can look, answer, and start and pause work. It cannot answer a
gate that spends money, raise a cap, or pair devices. It calls the hub on this computer's loopback
address only. Pairing, workflows, ACP sessions and metrics are not in this version.

## Developing

```bash
cargo test
cargo run --manifest-path generator/Cargo.toml   # after src/ changes: rewrites vibey.h
```

## Governance and licence

MIT. The project is run under its published
[doctrines](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/doctrines.md) and
[constitution](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md).
