- **A project can declare how its tests run.** `[gates] test_command`, `working_directory`
  and `services` in `vibey.toml` are told to the planner and to each BUILD session, BUILD's
  gates run in the working directory, and a plan that runs the test tool without the declared
  command is refused at DECOMPOSE. With none declared, nothing changes.
