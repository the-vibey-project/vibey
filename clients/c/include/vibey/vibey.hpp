// The C++17 interface of vibey-engine: vibey.h with ownership and exceptions.
//
// Data is the hub's own JSON, as text, so you can read it with the JSON library you already use.
#ifndef VIBEY_HPP
#define VIBEY_HPP

#include <vibey/vibey.h>

#include <cstdint>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace vibey {

/// Why a call failed.
class Error : public std::runtime_error {
public:
  Error(vibey_status status, const std::string &message, int http_status, int exit_code, std::string command)
      : std::runtime_error(message), status_(status), http_status_(http_status), exit_code_(exit_code),
        command_(std::move(command)) {}

  vibey_status status() const noexcept { return status_; }
  /// The hub's HTTP status for VIBEY_ERROR_REFUSED, otherwise 0.
  int http_status() const noexcept { return http_status_; }
  /// The command's exit code for VIBEY_ERROR_COMMAND, otherwise 0.
  int exit_code() const noexcept { return exit_code_; }
  /// What to run on the host for VIBEY_ERROR_SPEND_NEEDS_HOST, otherwise empty.
  const std::string &command() const noexcept { return command_; }

private:
  vibey_status status_;
  int http_status_;
  int exit_code_;
  std::string command_;
};

namespace detail {

struct Free {
  void operator()(vibey_client *client) const noexcept { vibey_client_free(client); }
  void operator()(vibey_events *events) const noexcept { vibey_events_free(events); }
  void operator()(vibey_error *error) const noexcept { vibey_error_free(error); }
  void operator()(char *text) const noexcept { vibey_string_free(text); }
};

template <typename T> using Owned = std::unique_ptr<T, Free>;

inline void check(vibey_status status, vibey_error *raw) {
  const Owned<vibey_error> error(raw);
  if (status == VIBEY_OK) {
    return;
  }
  const char *command = vibey_error_command(error.get());
  throw Error(status, vibey_error_message(error.get()), vibey_error_http_status(error.get()),
              vibey_error_exit_code(error.get()), command == nullptr ? "" : command);
}

inline std::string take(char *raw) {
  const Owned<char> text(raw);
  return text ? std::string(text.get()) : std::string();
}

} // namespace detail

/// A project's ledger in order. One thread at a time may use it.
class Events {
public:
  /// The next event as JSON, or nothing once caught up. Call it again later for what came since.
  std::optional<std::string> next() {
    char *event = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status = vibey_events_next(events_.get(), &event, &error);
    detail::check(status, error);
    if (event == nullptr) {
      return std::nullopt;
    }
    return detail::take(event);
  }

private:
  friend class Client;
  explicit Events(vibey_events *events) : events_(events) {}

  detail::Owned<vibey_events> events_;
};

/// How a command of the engine went.
struct Ran {
  int exit_code;
  std::string output;
  std::string errors;
};

/// A connection to the hub on this computer. Any thread may use it.
class Client {
public:
  /// Finds the hub through the installed engine; `start_hub` starts it when it is not running.
  static Client connect(bool start_hub = false) {
    vibey_client *client = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status = vibey_connect(start_hub, &client, &error);
    detail::check(status, error);
    return Client(client);
  }

  /// Connects to a loopback address you already know. `certificate` is a PEM file, or empty.
  static Client connect_to(const std::string &url, const std::string &token_file,
                           const std::string &certificate = {}) {
    vibey_client *client = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status = vibey_connect_to(
        url.c_str(), token_file.c_str(), certificate.empty() ? nullptr : certificate.c_str(), &client, &error);
    detail::check(status, error);
    return Client(client);
  }

  /// Calls a hub operation; `arguments` is a JSON object, as `vibey_call` describes.
  std::string call(const std::string &operation, const std::string &arguments = "{}") const {
    char *answer = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status = vibey_call(client_.get(), operation.c_str(), arguments.c_str(), &answer, &error);
    detail::check(status, error);
    return detail::take(answer);
  }

  /// Answers a gate; `gate_answer` is a JSON object such as `{"choice": "yes"}`.
  std::string answer_gate(const std::string &gate_id, const std::string &gate_answer,
                          const std::string &request_id = {}) const {
    char *answer = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status =
        vibey_answer_gate(client_.get(), gate_id.c_str(), gate_answer.c_str(),
                          request_id.empty() ? nullptr : request_id.c_str(), &answer, &error);
    detail::check(status, error);
    return detail::take(answer);
  }

  Events events(const std::string &project_id, std::int64_t after = 0) const {
    vibey_events *events = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status = vibey_events_open(client_.get(), project_id.c_str(), after, &events, &error);
    detail::check(status, error);
    return Events(events);
  }

  /// Runs `vibey` with these arguments, for what the hub does not carry.
  Ran run(const std::vector<std::string> &arguments) const {
    std::vector<const char *> words;
    words.reserve(arguments.size());
    for (const std::string &argument : arguments) {
      words.push_back(argument.c_str());
    }
    int exit_code = 0;
    char *output = nullptr;
    char *errors = nullptr;
    vibey_error *error = nullptr;
    const vibey_status status =
        vibey_run(client_.get(), words.data(), words.size(), &exit_code, &output, &errors, &error);
    detail::check(status, error);
    detail::Owned<char> errors_guard(errors);
    std::string printed = detail::take(output);
    return Ran{exit_code, std::move(printed), detail::take(errors_guard.release())};
  }

private:
  explicit Client(vibey_client *client) : client_(client) {}

  detail::Owned<vibey_client> client_;
};

} // namespace vibey

#endif
