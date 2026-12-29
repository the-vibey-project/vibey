/* Generated from clients/c/src by clients/c/generator. Do not edit.
 *
 * Text is UTF-8 and data is the hub's own JSON, described in docs/reference/hub-api.json.
 * An `error` argument may be NULL. */

#ifndef VIBEY_H
#define VIBEY_H

#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>

// What a call came to. Everything but `VIBEY_OK` comes with an error.
typedef enum vibey_status {
  VIBEY_OK = 0,
  // An argument was NULL, not UTF-8 or not the JSON the call takes; nothing was sent.
  VIBEY_ERROR_ARGUMENT = 1,
  // The machine or its files are not as they must be; nothing was sent.
  VIBEY_ERROR_CONFIG = 2,
  // A command of the engine or of uv failed; see `vibey_error_exit_code`.
  VIBEY_ERROR_COMMAND = 3,
  // The hub is not running.
  VIBEY_ERROR_HUB_DOWN = 4,
  // The hub refused the call; see `vibey_error_http_status`.
  VIBEY_ERROR_REFUSED = 5,
  // The hub did not answer.
  VIBEY_ERROR_UNREACHABLE = 6,
  // The gate spends money; `vibey_error_command` is what to run on the host.
  VIBEY_ERROR_SPEND_NEEDS_HOST = 7,
  // A defect in this library, stopped before it could reach your program.
  VIBEY_ERROR_INTERNAL = 8,
} vibey_status;

// A connection to the hub on this computer. Any thread may use it; free it with
// `vibey_client_free`.
typedef struct vibey_client vibey_client;

// A project's ledger in order. One thread at a time may use it; free it with
// `vibey_events_free`. It keeps its connection, so the client may be freed first.
typedef struct vibey_events vibey_events;

// Why a call failed. Free it with `vibey_error_free`.
typedef struct vibey_error vibey_error;

#ifdef __cplusplus
extern "C" {
#endif // __cplusplus

// This library's version, which is the version of the engine it expects.
const char *vibey_version(void);

// Finds the hub on this computer through the installed engine. With `start_hub`, runs
// `vibey hub start` when it is not running. With no engine installed it asks on the terminal
// before installing one, and without a terminal needs `VIBEY_ENGINE_INSTALL=yes`.
enum vibey_status vibey_connect(bool start_hub,
                                struct vibey_client **client,
                                struct vibey_error **error);

// Connects to a hub at a loopback address you already know. `certificate` is the PEM file to
// trust, or NULL. Nothing is sent until the first call.
enum vibey_status vibey_connect_to(const char *url,
                                   const char *token_file,
                                   const char *certificate,
                                   struct vibey_client **client,
                                   struct vibey_error **error);

// Frees a client. NULL is allowed.
void vibey_client_free(struct vibey_client *client);

// Calls a hub operation by its id in `docs/reference/hub-api.json`, such as `list_projects`.
// `arguments` is a JSON object of its path and query values by name, with the request under
// `body`; NULL when it takes none. `answer` receives the hub's JSON; free it with
// `vibey_string_free`. Answering a gate has its own function, and `abandon_project` must say
// `body.dry_run`.
enum vibey_status vibey_call(const struct vibey_client *client,
                             const char *operation,
                             const char *arguments,
                             char **answer,
                             struct vibey_error **error);

// Answers a gate with a JSON object such as `{"choice": "yes"}`. A dropped connection is
// retried under one request id: yours, or a new one when `request_id` is NULL. A gate that
// spends money is `VIBEY_ERROR_SPEND_NEEDS_HOST`.
enum vibey_status vibey_answer_gate(const struct vibey_client *client,
                                    const char *gate_id,
                                    const char *gate_answer,
                                    const char *request_id,
                                    char **answer,
                                    struct vibey_error **error);

// Opens a project's ledger after `after`, a `seq`; 0 is the start.
enum vibey_status vibey_events_open(const struct vibey_client *client,
                                    const char *project_id,
                                    int64_t after,
                                    struct vibey_events **events,
                                    struct vibey_error **error);

// The next event as JSON, or `VIBEY_OK` with `event` NULL once caught up. Call it again later
// for what came since: none is skipped or repeated. Free the event with `vibey_string_free`.
enum vibey_status vibey_events_next(struct vibey_events *events,
                                    char **event,
                                    struct vibey_error **error);

// Frees an event feed. NULL is allowed.
void vibey_events_free(struct vibey_events *events);

// Runs `vibey` with `count` arguments, for what the hub does not carry. `VIBEY_OK` means it
// ran: `exit_code` says how it went. `output` and `errors` receive what it printed; either may
// be NULL if you do not want it. Free them with `vibey_string_free`.
enum vibey_status vibey_run(const struct vibey_client *client,
                            const char *const *arguments,
                            size_t count,
                            int *exit_code,
                            char **output,
                            char **errors,
                            struct vibey_error **error);

// Frees a string this library gave you. NULL is allowed.
void vibey_string_free(char *text);

// The error's status; `VIBEY_OK` for NULL.
enum vibey_status vibey_error_status(const struct vibey_error *error);

// What went wrong, in words. It belongs to the error; never free it. Never holds the token.
const char *vibey_error_message(const struct vibey_error *error);

// The hub's HTTP status for `VIBEY_ERROR_REFUSED`, otherwise 0.
int vibey_error_http_status(const struct vibey_error *error);

// The command's exit code for `VIBEY_ERROR_COMMAND`, otherwise 0.
int vibey_error_exit_code(const struct vibey_error *error);

// What to run on the host for `VIBEY_ERROR_SPEND_NEEDS_HOST`, otherwise NULL. It belongs to
// the error; never free it.
const char *vibey_error_command(const struct vibey_error *error);

// Frees an error. NULL is allowed.
void vibey_error_free(struct vibey_error *error);

#ifdef __cplusplus
}  // extern "C"
#endif  // __cplusplus

#endif  /* VIBEY_H */
