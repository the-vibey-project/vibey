// The same journey through vibey.hpp.
#include <vibey/vibey.hpp>

#include <iostream>

#define CHECK(truth)                                                                               \
  do {                                                                                             \
    if (!(truth)) {                                                                                \
      std::cerr << "line " << __LINE__ << ": " << #truth << "\n";                                  \
      return 1;                                                                                    \
    }                                                                                              \
  } while (0)

int main(int argc, char **argv) {
  CHECK(argc == 3);
  std::optional<vibey::Events> events;
  {
    const vibey::Client client = vibey::Client::connect_to(argv[1], argv[2]);
    CHECK(client.call("list_projects").find("greeter") != std::string::npos);
    try {
      client.call("get_project_status", R"({"project_id": "gone"})");
      CHECK(!"refused");
    } catch (const vibey::Error &error) {
      CHECK(error.status() == VIBEY_ERROR_REFUSED && error.http_status() == 404);
    }
    client.answer_gate("g-free", R"({"choice": "yes"})");
    try {
      client.answer_gate("g-spend", R"({"choice": "yes"})");
      CHECK(!"refused");
    } catch (const vibey::Error &error) {
      CHECK(error.command() == "vibey answer g-spend");
    }
    const vibey::Ran ran = client.run({"--version"});
    CHECK(ran.exit_code == 0 && ran.output.find("vibey-engine") != std::string::npos);
    events = client.events("p1");
  }
  CHECK(events->next().value_or("").find("\"seq\":1") != std::string::npos);
  CHECK(!events->next().has_value());
  return 0;
}
