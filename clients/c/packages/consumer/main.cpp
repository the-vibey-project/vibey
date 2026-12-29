#include <vibey/vibey.hpp>

#include <iostream>

int main() {
  std::cout << vibey_version() << "\n";
  try {
    vibey::Client::connect_to("http://example.com", "/none");
  } catch (const vibey::Error &error) {
    return error.status() == VIBEY_ERROR_CONFIG ? 0 : 1;
  }
  return 1;
}
