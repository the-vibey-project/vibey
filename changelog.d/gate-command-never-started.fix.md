- **A gate command that cannot start no longer buys a repair session.** A missing program, a
  permission error or a bad executable format now parks the job at a
  `gate_command_unstartable` gate that names the command, the program and the directory, and
  offers `requeue` or `abandon`. Before a cycle's first BUILD session, vibey also looks up
  every planned verification command's program and parks once if one is not there. A script
  inside the worktree that the work was to create is still repaired, and REVIEW's checks park
  instead of reporting a finding about the code. Gates in containers are not looked up in
  advance, and a program missing inside the image still reads as a failing gate.
