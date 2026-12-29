---
description: Start vibey projects, answer their questions and follow their progress from a C or C++ program, through CMake, pkg-config, vcpkg or Conan.
---

# Use vibey from C or C++

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** vibey's C and C++ client is a compiled library with a C99 header and a C++17 one. Unpack
> it, point CMake at it, and a short program starts a project and answers its questions. It comes with
> **every vibey release after 1.1.0**; for an older one, step 1 builds it from a clone, which needs Rust. Allow about 15 minutes, plus
> [installing vibey](install.md) if you have not.

This page is for C and C++ developers. You need a **C99 or C++17 compiler** on macOS or Linux (arm64 or
x86_64), PostgreSQL 14 or newer, and Claude Code signed in.

## How it works

vibey's engine is a Python program with a local service, the **hub**. The library finds the engine, asks it
where the hub is, and calls the hub's API. It holds no vibey logic, so your program gets the same
behaviour as `vibey` in a terminal.

It presents the hub's **agent token**, which may look, answer questions that cost nothing, and start or
pause work. Building runs your coding engine, Claude Code by default, and uses that account. **There is no
spending cap until you set one**: `vibey budget set --max-cycle-dollars 10`.

## Do it

1. **Get the library.** If your vibey release is newer than 1.1.0,
   [download the archive](downloads.md) for your platform and unpack it: no Rust needed. Otherwise
   build it from a clone of vibey, with a Rust toolchain:

   ```bash
   git clone https://github.com/the-vibey-project/vibey.git && cd vibey
   cargo build --release --manifest-path clients/c/Cargo.toml
   python3 scripts/c_client_package.py archive --libraries clients/c/target/release --out dist-c
   tar -xzf dist-c/vibey-c-*.tar.gz -C dist-c
   ```

   You should have a folder with `include`, `lib` and the CMake files.

2. **Say where projects live.** Your program sends a name, and the hub chooses the folder. Add this to
   your own `vibey.toml`, or create it: `~/Library/Application Support/vibey/vibey.toml` on macOS,
   `~/.config/vibey/vibey.toml` on Linux.

   ```toml
   [hub]
   projects_root = "~/vibey-projects"
   ```

   A hub that is already running reads it after `vibey hub stop && vibey hub start`.

3. **Write the program.** In C++, save this as `main.cpp`:

   ```cpp
   #include <vibey/vibey.hpp>

   #include <iostream>

   int main() {
     try {
       auto vibey = vibey::Client::connect(/*start_hub=*/true);
       std::cout << vibey.call("create_project", R"({"body": {
         "name": "greeter",
         "intake": "A command-line program that greets a person by name."
       }})") << "\n";
       std::cout << vibey.call("list_gates") << "\n";
     } catch (const vibey::Error &error) {
       std::cerr << error.what() << "\n";
       return 1;
     }
   }
   ```

   And its `CMakeLists.txt`:

   ```cmake
   cmake_minimum_required(VERSION 3.20)
   project(greeter LANGUAGES CXX)
   find_package(vibey 1 CONFIG REQUIRED)
   add_executable(greeter main.cpp)
   target_compile_features(greeter PRIVATE cxx_std_17)
   target_link_libraries(greeter PRIVATE vibey::vibey)
   ```

4. **Build and run it**, naming the unpacked folder:

   ```bash
   cmake -B build -DCMAKE_PREFIX_PATH=/path/to/vibey-c-<version>-<platform>
   cmake --build build && ./build/greeter
   ```

   You should see the new project as JSON, then its open gates. The first question can take a minute to
   appear: call `list_gates` again until it does.

5. **Answer, then accept the design.** Take `gate_id` from the list:

   ```cpp
   vibey.answer_gate(gate_id, R"({"accept_defaults": true})");
   ```

   Nothing is built until someone accepts the design. When no question is left:

   ```bash
   vibey design accept PROJECT_ID --no-visual
   ```

   No `vibey` on your `PATH`? From code, that is `vibey.run({"design", "accept", project_id, "--no-visual"})`.

## The details

### Calling the hub

`call` takes an operation's id from
[`hub-api.json`](https://github.com/the-vibey-project/vibey/blob/develop/docs/reference/hub-api.json) and
one JSON object: the path and query values by name, and the request under `body`. It returns the hub's JSON
as text, for the JSON library you already use.

```cpp
vibey.call("get_digest", R"({"project_id": "..."})");
```

### In C

Every call returns a status, and hands back an error you free:

```c
#include <vibey/vibey.h>
#include <stdio.h>

int main(void) {
  vibey_client *client = NULL;
  vibey_error *error = NULL;
  char *projects = NULL;
  int failed = 0;
  if (vibey_connect(true, &client, &error) == VIBEY_OK &&
      vibey_call(client, "list_projects", NULL, &projects, &error) == VIBEY_OK) {
    puts(projects);
  } else {
    fprintf(stderr, "%s\n", vibey_error_message(error));
    failed = 1;
  }
  vibey_string_free(projects);
  vibey_error_free(error);
  vibey_client_free(client);
  return failed;
}
```

[`vibey.h`](https://github.com/the-vibey-project/vibey/blob/develop/clients/c/include/vibey/vibey.h) says
who frees what. A client may be shared between threads. An event feed belongs to one thread at a time.

### Answering a gate

A gate is a question that waits for an answer. The answer is the object vibey expects for its kind:

| Gate | Answer |
|---|---|
| A design interview (`question`), every suggested answer | `{"accept_defaults": true}` |
| A design interview, specific answers | `{"answers": {"QUESTION_ID": "answer"}}` |
| A review (`approval`) | `{"verdict": "accept"}`, or `{"verdict": "changes", "feedback": "..."}` |
| A choice (`choice`) | `{"choice": "OPTION"}`, one of the gate's `options` |

[`vibey gates`](../reference/cli.md#vibey-gates-project_id) lists the rest. An interview reads only the
first two shapes: any other answer counts as leaving every question unanswered.

A gate that spends money fails with `VIBEY_ERROR_SPEND_NEEDS_HOST`, and `error.command()`
(`vibey_error_command` in C) is what to run.

### Following a project

```cpp
auto events = vibey.events(project_id, /*after=*/0);
while (auto event = events.next()) {
  std::cout << *event << "\n";
}
```

`next` returns nothing once caught up. Call it again later for what came since: nothing is skipped or
repeated.

### pkg-config, vcpkg and Conan

- **pkg-config:** `pkg-config --cflags --libs vibey`, with `PKG_CONFIG_PATH` set to the folder's
  `lib/pkgconfig`.
- **vcpkg and Conan 2:** each release after 1.1.0 carries `vibey-c-recipes-<version>.tar.gz`. Unpack it, then
  `vcpkg install vibey-engine --overlay-ports=<folder>/vcpkg` or `conan create <folder>/conan`. The
  library is not in either tool's public index.
- **The static library:** link `vibey::static` instead of `vibey::vibey`.

### What it cannot do

- **Spend money.** A gate that spends, and the "deploy or stay local" choice, belong to the person at the
  computer. The error carries the `vibey answer` command to run.
- **Move work up the queue or raise a cap.** The agent token does not hold those permissions, so the hub
  answers HTTP 403.
- **Pair devices, or use workflows, ACP sessions or metrics.** These are not in this version.
- **Reach another computer.** It talks to the hub on this one only.

The [hub API](../reference/hub-api.md) page lists every scope and route.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| Exit code 78 and an install command | No engine is installed, and there is no terminal to ask on. | Run `vibey doctor` in a terminal and say yes, or set `VIBEY_ENGINE_INSTALL=yes`. |
| `the hub is stopped` | Nothing is serving on this computer. | `vibey hub start`, or let the program start it as step 3 does. |
| `the hub did not start` | Usually `VIBEY_PG_URL` is not set where the program runs. | `vibey doctor` names what is missing ([Install](install.md#read-what-vibey-doctor-says)). |
| Creating a project is refused | `[hub] projects_root` is empty, or the hub started before you set it. | Do step 2, then `vibey hub stop && vibey hub start`. |
| The project stays in DESIGN | It is waiting for an answer, or for you to accept the design. | `vibey gates`, then `vibey design accept PROJECT_ID --no-visual`. |
| CMake cannot find `vibey` | `CMAKE_PREFIX_PATH` does not name the unpacked folder. | Point it at the folder that holds `include` and `lib`. |
| `cannot open shared object file: libvibey.so`, or `Library not loaded` | The program moved away from the library. | Ship the library beside it and set the run path, or link `vibey::static`. |

## Where next

- [Install](install.md): PostgreSQL, the database and the rest of what the engine needs.
- [Drive a project from anywhere](drive-a-project.md): what happens after the design is accepted.
- [Hub API](../reference/hub-api.md): every operation and field, for all the clients.
- [Use vibey from Rust](use-from-rust.md): the crate this library is made of.

## Say it in one line

Connect, `call` an operation by name, answer its gates: the same hub from C or C++, with JSON in and out.
