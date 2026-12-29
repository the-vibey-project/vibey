#include <vibey/vibey.h>

#include <stdio.h>

int main(void) {
  vibey_client *client = NULL;
  puts(vibey_version());
  /* Refused before anything is sent: the address is not this computer. */
  return vibey_connect_to("http://example.com", "/none", NULL, &client, NULL) == VIBEY_ERROR_CONFIG ? 0 : 1;
}
