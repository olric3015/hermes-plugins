# exit-ref

`@exit:` references for Hermes: put `@exit:137`, `@exit:0xC0000005` or `@exit:SIGSEGV` in a
message and Hermes replaces it with what that exit code means: the signal behind a 128+N status
and its usual causes, what shells, Python, git, curl, pytest, GNU timeout and Docker mean by
small codes, and the Windows status behind a large code like an access violation.

An exit code is often the only clue a failed job leaves: `137` reads as "some error" until you
know it is SIGKILL, usually the out-of-memory killer; `-1073741819` is a crash, not a count;
`1` from grep is an answer, not an error. With `@exit:` the model starts from what the number
means instead of guessing.

## Install

```
hermes plugins install exit-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@exit:137                      an exit status 0-255, as a shell reports it
@exit:-9                       a negative returncode, as Python's subprocess reports a signal
@exit:0xC0000005               a Windows status, in hex, unsigned (3221225477) or signed (-1073741819)
@exit:SIGKILL                  a signal name (KILL and sigkill work too), with its numbers
@exit:"exit code 127, 141"     several values at once (up to 10)
```

Example, from the end-to-end test (a one-shot `hermes chat` turn). The message
`My build died with @exit:137 and the Windows runner said @exit:0xC0000005.`
reaches the model as the message followed by:

```
Exit code 137
  meaning   killed by signal 9: a shell reports 128 + the signal number
  signal    SIGKILL (kill): ends the process at once; it cannot be caught, blocked or ignored
  action    ends the process
  shell     bash on Linux prints "Killed"
  forms     a shell shows 128 + 9 = 137; Python's subprocess reports returncode -9; Node.js gives the signal name instead of a code
Common causes
  - memory ran out: the Linux OOM killer, or a container memory limit (Docker and Kubernetes report it as OOMKilled; dmesg or the container's events say so)
  - kill -9, or a supervisor that sends SIGKILL after a grace period (docker stop after 10 s, Kubernetes after terminationGracePeriodSeconds)
  - a time limit that ends jobs with SIGKILL (a CI step limit, timeout -s KILL)
  - on macOS: a binary whose code signature is invalid ("Killed: 9" right at start), or the system ending a process that used too much memory
Notes
  - nothing in the program ran on the way out: no cleanup handler, no final log line
  - a program can also call exit(137) itself, so this is a signal only by convention

Exit code 0xC0000005 (3221225477), a Windows exit code
  meaning   STATUS_ACCESS_VIOLATION: access violation: the program read or wrote memory it may not use (the Windows form of a segmentation fault)
  forms     0xC0000005 = 3221225477 = -1073741819 (signed)
Common causes
  - a null or dangling pointer in native code: the program, a DLL or a Python/Node extension module
  - a crash inside a driver-backed library (graphics, audio) the program loaded
```

What it knows:

- **Signals (129-192 and negative codes)**: the signal by its Linux number, with the macOS
  signal when the number means something else there (138 is SIGUSR1 on Linux, SIGBUS on
  macOS), what the signal does by default (ends the process, dumps core, or only pauses it, as
  Ctrl+Z gives 148), the text bash prints, and the usual causes of SIGKILL, SIGSEGV, SIGABRT,
  SIGBUS, SIGPIPE, SIGTERM and the rest.
- **Small codes**: the shell's own 126 and 127, and what well-known programs mean: grep and
  diff (1 is an answer), pytest (1-5), Python, Go and Rust panics, curl's common failures, GNU
  timeout (124), docker run (125-127), git (128, 129) and ssh (255). Codes 64-78 are named
  after BSD `sysexits.h`.
- **Windows**: the NTSTATUS behind codes like 0xC0000005 (access violation), 0xC00000FD (stack
  overflow), 0xC0000409 (fast fail, which `abort()` gives), 0xC000013A (Ctrl+C), 0xC0000135 (a
  missing DLL) and 0xC000007B (32/64-bit mismatch), the .NET and C++ exception codes, and
  9009, cmd.exe's command-not-found. An unknown status gets the `certutil -error` command
  that names it.
- **Numbers that cannot be what they seem**: a code above 255 cannot come from a Linux or
  macOS process (only the low 8 bits reach the parent), and 256, 512 and so on look like a raw
  wait status from Python's os.system.

Errors say what is wrong (`'C0000005' looks like a hex code; write it with 0x in front`, a
word that is neither a code nor a signal) and reach the model under Hermes's context warnings.

### Suggestions

In the TUI and the desktop app, `@exit:` followed by a code previews it as a suggestion
(`137 = killed by SIGKILL (128 + 9)`, `0xC0000005 = STATUS_ACCESS_VIOLATION`); with nothing
typed yet, it offers three examples. The classic CLI does not show reference suggestions.

## What it does not do

exit-ref explains the number you write; it never looks at a process, a log or the system. A
code's meaning is ultimately up to the program that returned it: the tables cover the
conventions and well-known programs, and say so when a code is a program's own choice.

## Security and footprint

- `register()` only registers one context reference provider (`@exit:`).
- It reads nothing but the text of the reference itself, and only when you write `@exit:` in a
  message.
- No network access, no subprocesses, no downloads, no credentials read, no files read or
  written. The plugin keeps no copy of what you write, but the `@exit:` reference and the
  explanation become part of the message sent to your model provider and saved in the session
  history.
- Standard library only (`re`).

## Development

```
python -m pytest tests                                          # unit tests, no Hermes needed
PYTHONPATH=<hermes checkout> python tests/e2e/exit_ref_e2e.py   # real hermes chat turns and TUI suggestions
hermes plugins validate exit-ref
```

The signal tables are written out by hand and checked against the system they describe: on
Linux against Python's `signal` module and glibc's `strsignal` texts, on macOS against its
`signal` module, and against a real shell killing itself with each common signal. On Windows
the tests check every listed status against ntdll's own message table and run real failures
(`os.abort()`, an uncaught KeyboardInterrupt, cmd.exe's unknown command) to see the codes they
leave.

## Changes

- **1.0.0**: first release.

MIT licensed.
