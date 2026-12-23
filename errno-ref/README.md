# errno-ref

`@errno:` references for Hermes: put `@errno:ECONNREFUSED`, `@errno:111`, `@errno:WinError:32` or
`@errno:-4058` in a message and Hermes replaces it with what that system error means: its text,
its number on Linux, macOS and Windows, the Python exception and Node.js code it becomes, and
its usual causes.

Error numbers are easy to misread because they are not the same everywhere: `[Errno 111]` is
"connection refused" on Linux, but the same error is 61 on macOS and 10061 on Windows, and 35
is EAGAIN on macOS but EDEADLK on Linux. Node.js on Windows reports its own numbers (`-4058` is
ENOENT), and `[Errno 8] nodename nor servname provided` from Python on macOS is a failed host
name lookup, not "exec format error". With `@errno:` the model starts from what the number means
on each system instead of guessing which one it came from.

## Install

```
hermes plugins install errno-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@errno:ECONNREFUSED                 an errno name (any case; EWOULDBLOCK and other aliases work)
@errno:111                          a number: what Linux, macOS and Windows each call it
@errno:-4058                        a negative number: Node.js's code on Windows, -errno, or a lookup error
@errno:WinError:32                  a Windows system error (also ERROR_SHARING_VIOLATION or WSAECONNREFUSED)
@errno:EAI_AGAIN                    a host name lookup error (ENOTFOUND, Node's name for it, works too)
@errno:FileNotFoundError            a Python exception: the errno values behind it
@errno:"[Errno 111] Connection refused"    a pasted error line: the error values in it are read, other words skipped
```

Example, from the end-to-end test (a one-shot `hermes chat` turn). The message
`My script says @errno:ECONNREFUSED and the Mac build said errno @errno:61.`
reaches the model as the message followed by, for the first reference:

```
ECONNREFUSED: Connection refused
  number    111 on Linux, 61 on macOS, 10061 in Python on Windows (WinError 10061, WSAECONNREFUSED)
  Python    ConnectionRefusedError
  Node.js   code "ECONNREFUSED"; errno -111 on Linux, -61 on macOS, -4078 on Windows
  meaning   the host answered, but nothing accepts connections on that port
Common causes
  - the server is not running, or has not finished starting
  - it listens on another port, or only on 127.0.0.1 while you connect to another address
  - inside a container, localhost is the container itself, not the host machine
  - a firewall that answers with a reset instead of dropping
```

and for the second, a number that means different things on Linux and macOS, one line per system
followed by both explanations:

```
Errno 61
  Linux     ENODATA: No data available
  macOS     ECONNREFUSED: Connection refused
  Windows   no errno with this number in Python
```

What it knows:

- **errno names**: about a hundred, with their numbers on Linux (x86, ARM and RISC-V numbering),
  macOS, and in Python on Windows (where socket errors carry Winsock numbers such as 10061), the
  strerror text, the OSError subclass Python raises (`FileNotFoundError`, `ConnectionResetError`,
  ...), and the Node.js code and errno on each system. The errors people meet most (ENOENT,
  EACCES, EADDRINUSE, ECONNRESET, EMFILE, ENOSPC, EXDEV and others) come with plain words and
  common causes.
- **Numbers**: what each system calls the number, then an explanation of each. A
  number that is also a host name lookup code on macOS or Windows, a Windows system error, or a
  negated errno says so.
- **Host name lookups**: getaddrinfo's EAI_ codes as Python's `socket.gaierror` reports them on
  each system, and as Node.js reports them (`getaddrinfo ENOTFOUND`, errno -3008). When a pasted
  line speaks of a lookup ("nodename nor servname", "Name or service not known"), that reading
  comes first.
- **Windows system errors**: the `[WinError N]` values met most often, with their English message,
  the errno and exception Python turns them into, and common causes for the sharing violation
  (32), access denied (5), missing DLL (126), bad executable (193) and refused or reset
  connections. An unknown one gets the `certutil -error` command that names it.

Errors say what is wrong (`'ECONNREFUSD' is not an errno`, a value with no error in it) and reach
the model under Hermes's context warnings.

### Suggestions

In the TUI and the desktop app, `@errno:` followed by a value previews it as a suggestion
(`ECONNREFUSED = Connection refused (111 Linux, 61 macOS, 10061 Windows)`,
`-4058 = ENOENT in Node.js on Windows`); with nothing typed yet, it offers three examples. The
classic CLI does not show reference suggestions.

## What it does not do

errno-ref explains the value you write; it never looks at a process, a file, a log or the
network. It covers errno, Windows system errors and lookup errors; a process's exit code is a
different number (the exit-ref plugin explains those), and HRESULT or NTSTATUS values are not
covered.

## Security and footprint

- `register()` only registers one context reference provider (`@errno:`).
- It reads nothing but the text of the reference itself, and only when you write `@errno:` in a
  message.
- No network access, no subprocesses, no downloads, no credentials read, no files read or
  written. The plugin keeps no copy of what you write, but the `@errno:` reference and the
  explanation become part of the message sent to your model provider and saved in the session
  history.
- Standard library only (`re`).

## Development

```
python -m pytest tests                                           # unit tests, no Hermes needed
PYTHONPATH=<hermes checkout> python tests/e2e/errno_ref_e2e.py   # real hermes chat turns and TUI suggestions
hermes plugins validate errno-ref
```

The tables are written out by hand and checked against the system they describe: on Linux
against Python's `errno` module, glibc's `strerror` and `gai_strerror` texts and the `socket`
module's lookup codes; on macOS against its `errno` and `socket` modules and `strerror`; on
Windows against Python's `errno` module, the exception and errno Python gives each Windows error,
and the system's own English message table. Wherever Node.js is installed, every Node.js number
is checked with `util.getSystemErrorName`.

## Changes

- **1.0.0**: first release.

MIT licensed.
