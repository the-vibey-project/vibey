/* Every function of vibey.h, against the hub tests/programs.rs serves. */
#include <vibey/vibey.h>

#include <stdio.h>
#include <string.h>

#define CHECK(truth)                                                                               \
  do {                                                                                             \
    if (!(truth)) {                                                                                \
      fprintf(stderr, "line %d: %s\n", __LINE__, #truth);                                          \
      return 1;                                                                                    \
    }                                                                                              \
  } while (0)

int main(int argc, char **argv) {
  vibey_client *client = NULL;
  vibey_events *events = NULL;
  vibey_error *error = NULL;
  char *text = NULL;
  const char *version[] = {"--version"};
  int code = -1;

  CHECK(argc == 3);
  CHECK(strcmp(vibey_version(), VIBEY_TEST_VERSION) == 0);
  CHECK(vibey_connect_to(argv[1], argv[2], NULL, &client, &error) == VIBEY_OK);
  CHECK(error == NULL);

  CHECK(vibey_call(client, "list_projects", NULL, &text, &error) == VIBEY_OK);
  CHECK(strstr(text, "greeter") != NULL);
  vibey_string_free(text);

  CHECK(vibey_call(client, "get_project_status", "{\"project_id\": \"gone\"}", &text, &error) == VIBEY_ERROR_REFUSED);
  CHECK(text == NULL);
  CHECK(vibey_error_status(error) == VIBEY_ERROR_REFUSED);
  CHECK(vibey_error_http_status(error) == 404);
  CHECK(strstr(vibey_error_message(error), "no such project") != NULL);
  CHECK(vibey_error_command(error) == NULL);
  vibey_error_free(error);

  CHECK(vibey_answer_gate(client, "g-free", "{\"choice\": \"yes\"}", NULL, &text, &error) == VIBEY_OK);
  vibey_string_free(text);
  CHECK(vibey_answer_gate(client, "g-spend", "{\"choice\": \"yes\"}", NULL, &text, &error) ==
        VIBEY_ERROR_SPEND_NEEDS_HOST);
  CHECK(strcmp(vibey_error_command(error), "vibey answer g-spend") == 0);
  vibey_error_free(error);

  CHECK(vibey_events_open(client, "p1", 0, &events, &error) == VIBEY_OK);
  CHECK(vibey_run(client, version, 1, &code, &text, NULL, &error) == VIBEY_OK);
  CHECK(code == 0 && strstr(text, "vibey-engine") != NULL);
  vibey_string_free(text);
  /* The feed keeps its own connection. */
  vibey_client_free(client);
  CHECK(vibey_events_next(events, &text, &error) == VIBEY_OK);
  CHECK(strstr(text, "\"seq\":1") != NULL);
  vibey_string_free(text);
  CHECK(vibey_events_next(events, &text, &error) == VIBEY_OK);
  CHECK(text == NULL);
  vibey_events_free(events);

  /* An error the caller has no use for, and freeing nothing. */
  CHECK(vibey_call(NULL, "list_projects", NULL, &text, NULL) == VIBEY_ERROR_ARGUMENT);
  vibey_client_free(NULL);
  vibey_events_free(NULL);
  vibey_string_free(NULL);
  vibey_error_free(NULL);
  return 0;
}
