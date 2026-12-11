"""Exit codes for ``@exit:``: what a process's exit code, a signal or a Windows status means. Nothing runs.

Standard library only (``re``): nothing here imports Hermes, so it runs unchanged under the admission
probe and in unit tests. The signal numbers and the texts a shell prints are written out here by hand
for Linux and macOS, not read from the ``signal`` module, so the tests can hold them against the real
``signal`` module and a real shell on each system as an independent check.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

MAX_TARGET_CHARS = 200
MAX_CODES = 10

EXAMPLES = ("137", "127", "0xC0000005")

# Signal numbers. Linux is the generic numbering (x86, ARM, RISC-V); macOS follows BSD.
LINUX_SIGNALS: Dict[int, str] = {
    1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 4: "SIGILL", 5: "SIGTRAP", 6: "SIGABRT", 7: "SIGBUS",
    8: "SIGFPE", 9: "SIGKILL", 10: "SIGUSR1", 11: "SIGSEGV", 12: "SIGUSR2", 13: "SIGPIPE",
    14: "SIGALRM", 15: "SIGTERM", 16: "SIGSTKFLT", 17: "SIGCHLD", 18: "SIGCONT", 19: "SIGSTOP",
    20: "SIGTSTP", 21: "SIGTTIN", 22: "SIGTTOU", 23: "SIGURG", 24: "SIGXCPU", 25: "SIGXFSZ",
    26: "SIGVTALRM", 27: "SIGPROF", 28: "SIGWINCH", 29: "SIGIO", 30: "SIGPWR", 31: "SIGSYS",
}
MACOS_SIGNALS: Dict[int, str] = {
    1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 4: "SIGILL", 5: "SIGTRAP", 6: "SIGABRT", 7: "SIGEMT",
    8: "SIGFPE", 9: "SIGKILL", 10: "SIGBUS", 11: "SIGSEGV", 12: "SIGSYS", 13: "SIGPIPE",
    14: "SIGALRM", 15: "SIGTERM", 16: "SIGURG", 17: "SIGSTOP", 18: "SIGTSTP", 19: "SIGCONT",
    20: "SIGCHLD", 21: "SIGTTIN", 22: "SIGTTOU", 23: "SIGIO", 24: "SIGXCPU", 25: "SIGXFSZ",
    26: "SIGVTALRM", 27: "SIGPROF", 28: "SIGWINCH", 29: "SIGINFO", 30: "SIGUSR1", 31: "SIGUSR2",
}
_ALIASES = {"SIGIOT": "SIGABRT", "SIGPOLL": "SIGIO", "SIGCLD": "SIGCHLD"}
LINUX_RTMIN = 34  # SIGRTMIN as programs see it with glibc; 32 and 33 are kept by glibc for threads

# What bash prints on Linux when a job dies from the signal (glibc's strsignal text).
LINUX_TEXT: Dict[str, str] = {
    "SIGHUP": "Hangup", "SIGINT": "Interrupt", "SIGQUIT": "Quit", "SIGILL": "Illegal instruction",
    "SIGTRAP": "Trace/breakpoint trap", "SIGABRT": "Aborted", "SIGBUS": "Bus error",
    "SIGFPE": "Floating point exception", "SIGKILL": "Killed", "SIGUSR1": "User defined signal 1",
    "SIGSEGV": "Segmentation fault", "SIGUSR2": "User defined signal 2", "SIGPIPE": "Broken pipe",
    "SIGALRM": "Alarm clock", "SIGTERM": "Terminated", "SIGSTKFLT": "Stack fault",
    "SIGCHLD": "Child exited", "SIGCONT": "Continued", "SIGSTOP": "Stopped (signal)",
    "SIGTSTP": "Stopped", "SIGTTIN": "Stopped (tty input)", "SIGTTOU": "Stopped (tty output)",
    "SIGURG": "Urgent I/O condition", "SIGXCPU": "CPU time limit exceeded",
    "SIGXFSZ": "File size limit exceeded", "SIGVTALRM": "Virtual timer expired",
    "SIGPROF": "Profiling timer expired", "SIGWINCH": "Window changed", "SIGIO": "I/O possible",
    "SIGPWR": "Power failure", "SIGSYS": "Bad system call",
}

# Default action: "term" ends the process, "core" ends it with a core dump, "ignore" and "stop" do not end it.
_CORE = {"SIGQUIT", "SIGILL", "SIGTRAP", "SIGABRT", "SIGBUS", "SIGFPE", "SIGSEGV", "SIGXCPU", "SIGXFSZ",
         "SIGSYS", "SIGEMT"}
_IGNORE = {"SIGCHLD", "SIGCONT", "SIGURG", "SIGWINCH", "SIGINFO"}
_STOP = {"SIGSTOP", "SIGTSTP", "SIGTTIN", "SIGTTOU"}
_UNCATCHABLE = {"SIGKILL", "SIGSTOP"}

SIGNAL_WORDS: Dict[str, str] = {
    "SIGHUP": "hangup: the terminal or the ssh session that started it closed; daemons often take it as "
              "\"reload your config\"",
    "SIGINT": "interrupt: Ctrl+C in the terminal",
    "SIGQUIT": "quit with a core dump: Ctrl+\\ in the terminal",
    "SIGILL": "illegal instruction: the CPU met an instruction it cannot run",
    "SIGTRAP": "trace or breakpoint trap",
    "SIGABRT": "abort: the program stopped itself by calling abort()",
    "SIGBUS": "bus error: a memory access the hardware could not complete",
    "SIGFPE": "arithmetic error (the name says floating point, but integer division by zero is the usual cause)",
    "SIGKILL": "kill: ends the process at once; it cannot be caught, blocked or ignored",
    "SIGUSR1": "user-defined signal 1: its meaning is up to the program",
    "SIGUSR2": "user-defined signal 2: its meaning is up to the program",
    "SIGSEGV": "segmentation fault: the program touched memory it may not use",
    "SIGPIPE": "broken pipe: the program wrote to a pipe or socket whose reader had gone",
    "SIGALRM": "alarm clock: a timer set with alarm() ran out",
    "SIGTERM": "terminate: the ordinary request to stop, which a program can catch to clean up",
    "SIGSTKFLT": "stack fault on a coprocessor (unused on current Linux)",
    "SIGCHLD": "a child process stopped or ended",
    "SIGCONT": "continue a stopped process",
    "SIGSTOP": "stop (pause) the process; it cannot be caught, blocked or ignored",
    "SIGTSTP": "stop from the terminal: Ctrl+Z",
    "SIGTTIN": "a background job tried to read from the terminal",
    "SIGTTOU": "a background job tried to write to the terminal",
    "SIGURG": "urgent data arrived on a socket",
    "SIGXCPU": "the CPU time limit (ulimit -t) ran out",
    "SIGXFSZ": "the file size limit (ulimit -f) was exceeded",
    "SIGVTALRM": "a virtual timer ran out",
    "SIGPROF": "a profiling timer ran out",
    "SIGWINCH": "the terminal window changed size",
    "SIGIO": "input or output is possible on a file descriptor",
    "SIGPWR": "power failure",
    "SIGSYS": "bad system call",
    "SIGEMT": "emulator trap",
    "SIGINFO": "status request: Ctrl+T in the terminal (macOS)",
}

SIGNAL_CAUSES: Dict[str, List[str]] = {
    "SIGHUP": ["the terminal window or ssh connection closed while it ran (nohup, tmux or screen keep a job alive)"],
    "SIGINT": ["someone pressed Ctrl+C", "a supervisor or test runner that stops jobs with SIGINT"],
    "SIGILL": ["a binary built for a newer CPU than this one (AVX or AVX-512 instructions, for example)",
               "a corrupted binary or a broken download"],
    "SIGTRAP": ["a breakpoint compiled into the program, with no debugger attached",
                "a runtime that traps on a fatal error (Swift, for example, on a failed force-unwrap)"],
    "SIGABRT": ["a failed assert() in C or C++",
                "an uncaught C++ exception (std::terminate)",
                "the C library found heap corruption (\"double free\", \"malloc(): corrupted ...\")",
                "a Rust panic in a program built with panic = \"abort\""],
    "SIGBUS": ["a memory-mapped file was truncated while it was mapped",
               "shared memory ran out: in Docker the default /dev/shm is 64 MB, which data loaders "
               "(PyTorch, for example) fill quickly; --shm-size raises it"],
    "SIGFPE": ["an integer division by zero in native code", "INT_MIN / -1 in C"],
    "SIGKILL": ["memory ran out: the Linux OOM killer, or a container memory limit (Docker and Kubernetes "
                "report it as OOMKilled; dmesg or the container's events say so)",
                "kill -9, or a supervisor that sends SIGKILL after a grace period (docker stop after 10 s, "
                "Kubernetes after terminationGracePeriodSeconds)",
                "a time limit that ends jobs with SIGKILL (a CI step limit, timeout -s KILL)",
                "on macOS: a binary whose code signature is invalid (\"Killed: 9\" right at start), or "
                "the system ending a process that used too much memory"],
    "SIGUSR1": ["another process sent it and this program has no handler, so the default action ended it"],
    "SIGUSR2": ["another process sent it and this program has no handler, so the default action ended it"],
    "SIGSEGV": ["a null or dangling pointer in native code (C, C++, a Python or Node extension module)",
                "a stack overflow from very deep recursion (in Python, a recursion limit set far too high)",
                "a crash inside a native library the program loaded"],
    "SIGPIPE": ["the reading end of a pipe exited first, as in `cmd | head`; usually harmless, but "
                "`set -o pipefail` makes the pipeline fail",
                "the other side closed a socket the program was writing to"],
    "SIGALRM": ["a timeout built on alarm() went off and the program had no handler for it"],
    "SIGTERM": ["kill with no signal given (SIGTERM is the default)",
                "docker stop, Kubernetes deleting a pod, systemctl stop or a supervisor shutting it down",
                "a time limit that stops jobs politely first (GNU timeout itself reports 124 instead, "
                "unless run with --preserve-status)"],
    "SIGXCPU": ["a CPU time limit set with ulimit -t, setrlimit or a batch scheduler"],
    "SIGXFSZ": ["a file size limit set with ulimit -f or setrlimit"],
    "SIGSYS": ["a seccomp filter blocked a system call (Docker, Flatpak, systemd sandboxing, a browser sandbox)"],
}

# BSD <sysexits.h>: some programs (mail tools, some CLIs) use these on purpose.
SYSEXITS: Dict[int, Tuple[str, str]] = {
    64: ("EX_USAGE", "the command was used incorrectly (wrong arguments or options)"),
    65: ("EX_DATAERR", "the input data was wrong"),
    66: ("EX_NOINPUT", "an input file did not exist or was not readable"),
    67: ("EX_NOUSER", "the user named does not exist"),
    68: ("EX_NOHOST", "the host named does not exist"),
    69: ("EX_UNAVAILABLE", "a service is unavailable"),
    70: ("EX_SOFTWARE", "an internal software error"),
    71: ("EX_OSERR", "an operating system error (cannot fork, for example)"),
    72: ("EX_OSFILE", "a system file is missing or wrong"),
    73: ("EX_CANTCREAT", "an output file could not be created"),
    74: ("EX_IOERR", "an input or output error"),
    75: ("EX_TEMPFAIL", "a temporary failure; trying again later may work"),
    76: ("EX_PROTOCOL", "the remote side broke the protocol"),
    77: ("EX_NOPERM", "permission denied"),
    78: ("EX_CONFIG", "a configuration error"),
}

# What well-known programs mean by a code, as (program, meaning).
KNOWN: Dict[int, List[Tuple[str, str]]] = {
    0: [("everyone", "success")],
    1: [("grep", "no line matched (an answer, not an error)"),
        ("diff, cmp", "the files differ (an answer, not an error)"),
        ("test, [", "the condition is false"),
        ("pytest", "some tests failed"),
        ("Python", "an uncaught exception, or sys.exit(\"message\")"),
        ("Node.js", "an uncaught exception"),
        ("ruff, eslint, mypy", "problems were found"),
        ("Windows", "taskkill /F and Python's Popen.kill() end a process with 1, and `cmd /c` with an "
                    "unknown command ends with 1 too")],
    2: [("bash", "a shell builtin misused or a syntax error"),
        ("grep, diff", "trouble: a real error, not a mismatch"),
        ("Python", "a script file that cannot be opened, or bad arguments under argparse"),
        ("make", "a target failed"),
        ("pytest", "the run was interrupted (Ctrl+C)"),
        ("Go", "a panic: the runtime exits with 2"),
        ("ls", "serious trouble, such as a path given on the command line that cannot be read")],
    3: [("pytest", "an internal error")],
    4: [("pytest", "a usage error (bad options)")],
    5: [("pytest", "no tests were collected")],
    6: [("curl", "could not resolve the host name")],
    7: [("curl", "could not connect to the host")],
    22: [("curl", "the server returned an HTTP error (with -f or --fail)")],
    28: [("curl", "the operation timed out")],
    35: [("curl", "the TLS/SSL handshake failed")],
    52: [("curl", "the server sent nothing back")],
    56: [("curl", "receiving data failed (the connection was reset)")],
    60: [("curl", "the server's certificate could not be verified")],
    101: [("Rust", "a panic in the main thread")],
    124: [("GNU timeout", "the command ran out of time and was stopped")],
    125: [("GNU timeout", "timeout itself failed"),
          ("docker run", "Docker itself failed before the container ran"),
          ("git bisect run", "skip this commit")],
    126: [("shell", "the command was found but could not be run: no execute permission, a directory, or "
                    "a binary for another system or CPU"),
          ("docker run, timeout", "the same: the command could not be run")],
    127: [("shell", "command not found: a typo, a PATH that lacks it, a #! line naming an interpreter that "
                    "does not exist, or a missing shared library (\"error while loading shared libraries\")"),
          ("docker run, timeout", "the same: the command was not found")],
    128: [("git", "a fatal error (\"fatal: ...\")"),
          ("bash", "an invalid argument to exit")],
    129: [("git", "a usage error (an unknown option)")],
    130: [("Python", "Ctrl+C: since Python 3.8 an uncaught KeyboardInterrupt ends Python with SIGINT itself")],
    255: [("ssh", "ssh itself failed (connection refused, host key or authentication); a remote command's "
                  "own exit code passes through unchanged"),
          ("any program", "exit(-1) or another value out of 0-255, reduced to 255")],
}

_SHELL = {
    0: "success",
    1: "general failure: the program says something went wrong; its own error output says what",
    2: "a usage error by convention (wrong arguments), though for some programs it is any serious error",
    126: "the command was found but could not be run",
    127: "command not found",
    128: "a fatal error (programs that use it pick it themselves; a signal starts at 129)",
    255: "the highest exit status; programs return it for exit(-1) or their own failures",
}

# Windows statuses a process can end with: name, what it means, common causes.
WINDOWS: Dict[int, Tuple[str, str, List[str]]] = {
    0xC0000005: ("STATUS_ACCESS_VIOLATION", "access violation: the program read or wrote memory it may not use "
                 "(the Windows form of a segmentation fault)",
                 ["a null or dangling pointer in native code: the program, a DLL or a Python/Node extension module",
                  "a crash inside a driver-backed library (graphics, audio) the program loaded"]),
    0xC00000FD: ("STATUS_STACK_OVERFLOW", "stack overflow",
                 ["very deep or endless recursion (the main thread's stack is 1 MB by default on Windows)"]),
    0xC0000409: ("STATUS_STACK_BUFFER_OVERRUN", "a fast fail: the program ended itself at once",
                 ["abort() in a program built with the current Visual C++ runtime (Python's os.abort() ends "
                  "this way)",
                  "despite the name, mostly a deliberate __fastfail: a security check failed, an invalid "
                  "parameter reached the C runtime, or a fatal error the program chose not to report",
                  "a real buffer overrun on the stack, caught by /GS"]),
    0xC000013A: ("STATUS_CONTROL_C_EXIT", "ended by Ctrl+C or Ctrl+Break, or its console window was closed",
                 ["Python ends with this on Windows when a KeyboardInterrupt is not caught"]),
    0xC0000135: ("STATUS_DLL_NOT_FOUND", "a DLL the program needs could not be found",
                 ["the Visual C++ Redistributable (or another runtime) is not installed",
                  "the DLL is not next to the program or on PATH"]),
    0xC0000139: ("STATUS_ENTRYPOINT_NOT_FOUND", "a DLL was found but lacks a function the program needs",
                 ["an older or different version of the DLL earlier on PATH"]),
    0xC0000142: ("STATUS_DLL_INIT_FAILED", "a DLL failed while starting up",
                 ["a service or scheduled task starting a program that needs a desktop",
                  "the desktop heap ran out (many processes started at once)"]),
    0xC000007B: ("STATUS_INVALID_IMAGE_FORMAT", "the program or a DLL it loads is not a valid image for this system",
                 ["a 32-bit program loading a 64-bit DLL, or the other way round", "a damaged file"]),
    0xC0000374: ("STATUS_HEAP_CORRUPTION", "heap corruption was detected",
                 ["a double free or a buffer overrun in native code"]),
    0xC0000094: ("STATUS_INTEGER_DIVIDE_BY_ZERO", "integer division by zero in native code", []),
    0xC000001D: ("STATUS_ILLEGAL_INSTRUCTION", "illegal instruction: the CPU met an instruction it cannot run",
                 ["a binary built for a newer CPU than this one (AVX or AVX-512 instructions, for example)"]),
    0xC0000096: ("STATUS_PRIVILEGED_INSTRUCTION", "a privileged instruction ran in a normal program", []),
    0x80000003: ("STATUS_BREAKPOINT", "a breakpoint was hit with no debugger attached",
                 ["__debugbreak() or DebugBreak() compiled into the program"]),
    0xC0000017: ("STATUS_NO_MEMORY", "not enough virtual memory",
                 ["the page file is too small or memory ran out"]),
    0xC000012D: ("STATUS_COMMITMENT_LIMIT", "the system's commit limit was reached: memory and page file are full", []),
    0xC0000420: ("STATUS_ASSERTION_FAILURE", "an assertion failed", []),
    0xC0000602: ("STATUS_FAIL_FAST_EXCEPTION", "a fail-fast exception: the program asked to end at once", []),
    0xC0000022: ("STATUS_ACCESS_DENIED", "access denied",
                 ["the program could not start or open what it needed: permissions, or security software "
                  "(antivirus, AppLocker) blocking it"]),
    0xC0000006: ("STATUS_IN_PAGE_ERROR", "part of the program could not be read into memory",
                 ["the program runs from a network drive or USB disk that went away", "a disk error"]),
    0xC0000194: ("STATUS_POSSIBLE_DEADLOCK", "a possible deadlock was detected", []),
    0x40010004: ("DBG_TERMINATE_PROCESS", "the process was ended by a debugger", []),
    0x40000015: ("STATUS_FATAL_APP_EXIT", "the program ended itself with a fatal application exit (FatalAppExit)", []),
}

# Not NTSTATUS values but exception codes that runtimes raise, which become the exit code when unhandled.
WINDOWS_EXCEPTIONS: Dict[int, Tuple[str, str]] = {
    0xE0434352: (".NET", "an unhandled .NET exception (the CLR's exception code); the console or the "
                         "Application event log shows which one"),
    0xE06D7363: ("Visual C++", "an unhandled C++ exception thrown with throw"),
}

WINDOWS_SMALL: Dict[int, str] = {
    9009: "cmd.exe's error level for \"is not recognized as an internal or external command\", the Windows "
          "command-not-found (a batch file or `cmd /c \"name & exit\"` passes it on; a plain `cmd /c name` ends with 1)",
}

_NUMBER = re.compile(r"^[+-]?(?:0x[0-9a-f]+|\d+)$", re.IGNORECASE)
_SIGNAL = re.compile(r"^(?:sig)?([a-z][a-z0-9]{1,8})$", re.IGNORECASE)
_BARE_HEX = re.compile(r"^[0-9a-f]{8}$", re.IGNORECASE)  # digits-only values are numbers by then
_SPLIT = re.compile(r"[\s,;=:]+")
_FILLER = {"exit", "exited", "code", "codes", "status", "rc", "returncode", "exitcode", "exit_code",
           "with", "and", "or"}


def signal_name(number: int, table: Dict[int, str]) -> Optional[str]:
    return table.get(number)


def _linux_name(number: int) -> Optional[str]:
    if number in LINUX_SIGNALS:
        return LINUX_SIGNALS[number]
    if 32 <= number < LINUX_RTMIN:
        return f"signal {number} (kept by glibc for its threads)"
    if LINUX_RTMIN <= number <= 64:
        return f"SIGRTMIN+{number - LINUX_RTMIN}"
    return None


def signal_phrase(name: str) -> str:
    """``SIGKILL (kill): ends the process at once; ...`` from the signal's words."""
    words = SIGNAL_WORDS[name]
    short, sep, rest = words.partition(": ")
    if sep:
        return f"{name} ({short}): {rest}"
    return f"{name}: {words}"


def _shell_text(name: str) -> str:
    core = ", with \"(core dumped)\" after it when a core file was written" if name in _CORE else ""
    return f"bash on Linux prints \"{LINUX_TEXT[name]}\"{core}"


def _action(name: str) -> str:
    if name in _CORE:
        return "ends the process and may write a core dump"
    if name in _IGNORE:
        return "ignored unless the program handles it, so it does not normally end a process"
    if name in _STOP:
        return "stops (pauses) the process; a stopped process has not exited"
    return "ends the process"


def _row(label: str, text: str) -> str:
    return f"  {label:<9} {text}".rstrip()


def _bullets(title: str, items: List[str]) -> List[str]:
    return [title] + [f"  - {item}" for item in items] if items else []


def _signal_rows(number: int, shown_as: str) -> Tuple[List[str], List[str], List[str]]:
    """Rows, causes and notes for a process that a signal ended."""
    rows: List[str] = []
    notes: List[str] = []
    linux = _linux_name(number)
    mac = MACOS_SIGNALS.get(number)
    if linux and linux.startswith("SIG") and "+" not in linux:
        rows.append(_row("signal", signal_phrase(linux)))
        rows.append(_row("action", _action(linux)))
        if linux in LINUX_TEXT:
            rows.append(_row("shell", _shell_text(linux)))
    elif linux:
        rows.append(_row("signal", f"{linux} on Linux" + ("" if "glibc" in linux else
                                                             ": a real-time signal, its meaning is up to the program")))
    else:
        rows.append(_row("signal", f"{number} is not a signal Linux or macOS sends"))
    if mac and mac != linux:
        rows.append(_row("macOS", f"signal {number} is {signal_phrase(mac)}"))
    elif not mac and linux:
        rows.append(_row("macOS", f"has no signal {number}"))
    rows.append(_row("forms", f"a shell shows 128 + {number} = {128 + number}; Python's subprocess reports "
                              f"returncode -{number}; Node.js gives the signal name instead of a code"))
    name = linux if linux in SIGNAL_CAUSES else mac if mac in SIGNAL_CAUSES else None
    causes = list(SIGNAL_CAUSES.get(name, [])) if name else []
    if linux in _STOP or mac in _STOP:
        stopped = linux if linux in _STOP else mac
        notes.append(f"{stopped} pauses a job instead of ending it; bash reports {shown_as} for a job "
                     f"stopped this way (fg or kill -CONT resumes it)")
    if "SIGKILL" in (linux, mac):
        notes.append("nothing in the program ran on the way out: no cleanup handler, no final log line")
    return rows, causes, notes


def unix_status(n: int) -> Tuple[List[str], List[str], List[str], List[Tuple[str, str]]]:
    """Rows, causes, notes and known program meanings for an exit status 0-255."""
    rows: List[str] = []
    causes: List[str] = []
    notes: List[str] = []
    if n in _SHELL:
        rows.append(_row("meaning", _SHELL[n]))
    elif n in SYSEXITS:
        name, words = SYSEXITS[n]
        rows.append(_row("meaning", f"{name} in BSD sysexits.h: {words}"))
        notes.append("only programs that follow sysexits.h mean this; for others it is just their own code")
    elif 129 <= n <= 192:
        signal_number = n - 128
        verb = "stopped" if _linux_name(signal_number) in _STOP else "killed"
        rows.append(_row("meaning", f"{verb} by signal {signal_number}: a shell reports 128 + the signal number"))
        more_rows, causes, notes = _signal_rows(signal_number, str(n))
        rows.extend(more_rows)
        notes.append(f"a program can also call exit({n}) itself, so this is a signal only by convention")
    else:
        rows.append(_row("meaning", "a code the program chose itself; its documentation or error output says what"))
    known = [] if n == 0 else list(KNOWN.get(n, []))
    return rows, causes, notes, known


def _hex(u: int) -> str:
    return f"0x{u:08X}"


def windows_status(u: int) -> Tuple[List[str], List[str], List[str]]:
    """Rows, causes and notes for a 32-bit Windows exit code (unsigned)."""
    rows: List[str] = []
    causes: List[str] = []
    notes: List[str] = []
    signed = u - (1 << 32) if u >= 1 << 31 else u
    forms = _hex(u) if u == signed else f"{_hex(u)} = {u} = {signed} (signed)"
    if u in WINDOWS:
        name, words, causes = WINDOWS[u]
        rows.append(_row("meaning", f"{name}: {words}"))
        rows.append(_row("forms", forms))
        causes = list(causes)
    elif u in WINDOWS_EXCEPTIONS:
        runtime, words = WINDOWS_EXCEPTIONS[u]
        rows.append(_row("meaning", words))
        rows.append(_row("forms", forms))
    elif u in WINDOWS_SMALL:
        rows.append(_row("meaning", WINDOWS_SMALL[u]))
    else:
        severity = u >> 30
        if (u >> 28) == 0xE:
            rows.append(_row("meaning", "an exception code a program or runtime raised itself and did not handle"))
        elif severity == 3:
            rows.append(_row("meaning", "a Windows NTSTATUS error: the process ended because of an error Windows "
                                        "raised; this plugin does not list this one"))
            notes.append(f"`certutil -error {_hex(u)}` on Windows prints its name and text")
        elif severity in (1, 2):
            rows.append(_row("meaning", "an NTSTATUS warning or information value; unusual as an exit code"))
            notes.append(f"`certutil -error {_hex(u)}` on Windows prints its name and text")
        else:
            rows.append(_row("meaning", "a code the program chose itself; Windows exit codes are 32 bits, so any "
                                        "number can appear"))
        if u >= 1 << 16:
            rows.append(_row("forms", forms))
    if u > 255 and (u >> 28) not in (0x4, 0x8, 0xC, 0xE):  # a status, not a number a program picked
        notes.append(f"on Linux and macOS a process cannot return this: only the low 8 bits reach the parent, "
                     f"so exit({u}) shows as {u & 255}")
        if u <= 0xFFFF and u % 256 == 0:
            notes.append(f"if it came from Python's os.system or a raw wait status on Linux or macOS, it "
                         f"means exit code {u >> 8}")
    return rows, causes, notes


def _negative(n: int) -> Tuple[List[str], List[str], List[str]]:
    number = -n
    rows = [_row("meaning", f"as a returncode from Python's subprocess or asyncio: killed by signal {number}")]
    more_rows, causes, notes = _signal_rows(number, str(128 + number))
    rows.extend(more_rows)
    notes.append(f"if a program called exit({n}) itself instead, a shell sees {n & 255}")
    return rows, causes, notes


def read_value(token: str) -> Tuple[str, object]:
    """("number", int) or ("signal", canonical name); ValueError when it is neither."""
    text = token.strip()
    if _NUMBER.match(text):
        digits = text.lstrip("+-")
        if len(digits) > 20:
            raise ValueError(f"{token!r} is too long to be an exit code")
        return "number", int(text, 0) if digits.lower().startswith("0x") else int(text, 10)
    if _BARE_HEX.match(text):
        raise ValueError(f"{token!r} looks like a hex code; write it with 0x in front: 0x{text.upper()}")
    match = _SIGNAL.match(text)
    if match:
        name = "SIG" + match.group(1).upper()
        name = _ALIASES.get(name, name)
        if name in SIGNAL_WORDS:
            return "signal", name
        raise ValueError(f"{token!r} is not an exit code or a signal name: try 137, 0xC0000005, -9 or SIGKILL")
    if re.match(r"^[+-]?0x", text, re.IGNORECASE):
        raise ValueError(f"{token!r} is not a number; hex needs only 0-9 and a-f after 0x")
    raise ValueError(f"{token!r} is not an exit code or a signal name: try 137, 0xC0000005, -9 or SIGKILL")


def describe_number(n: int, written: str) -> List[str]:
    title = f"Exit code {written}" + (f" ({n})" if written.lower().lstrip("+-").startswith("0x") else "")
    known: List[Tuple[str, str]] = []
    if 0 <= n <= 255:
        rows, causes, notes, known = unix_status(n)
    elif -64 <= n <= -1:
        rows, causes, notes = _negative(n)
    elif -(1 << 31) <= n <= (1 << 32) - 1:
        rows, causes, notes = windows_status(n & 0xFFFFFFFF)
        if n < 0 or n > 0xFFFF:
            title += ", a Windows exit code"
    else:
        raise ValueError(f"{written} does not fit in 32 bits; no process exit code is that large")
    lines = [title] + rows
    if known:
        width = max(len(program) for program, _ in known)
        lines.append("Known meanings")
        lines.extend(f"  {program:<{width}}  {meaning}" for program, meaning in known)
    lines += _bullets("Common causes", causes)
    lines += _bullets("Notes", notes)
    return lines


def describe_signal(name: str) -> List[str]:
    linux = next((number for number, value in LINUX_SIGNALS.items() if value == name), None)
    mac = next((number for number, value in MACOS_SIGNALS.items() if value == name), None)
    where = []
    if linux and linux == mac:
        where.append(f"{linux} on Linux and macOS")
    else:
        if linux:
            where.append(f"{linux} on Linux")
        if mac:
            where.append(f"{mac} on macOS")
    lines = [f"Signal {name} ({', '.join(where)})", _row("meaning", SIGNAL_WORDS[name]), _row("action", _action(name))]
    if name in LINUX_TEXT:
        lines.append(_row("shell", _shell_text(name)))
    forms = []
    if linux and linux == mac:
        forms.append(f"{128 + linux} in a shell")
    else:
        for system, number in (("Linux", linux), ("macOS", mac)):
            if number:
                forms.append(f"{128 + number} in a shell on {system}")
    numbers = sorted({number for number in (linux, mac) if number})
    forms.append("returncode " + " or ".join(f"-{number}" for number in numbers) + " in Python's subprocess")
    lines.append(_row("exit code", "; ".join(forms)))
    lines += _bullets("Common causes", SIGNAL_CAUSES.get(name, []))
    notes = []
    if name in _UNCATCHABLE:
        notes.append("it cannot be caught, blocked or ignored")
    if not linux or not mac:
        notes.append(f"{name} exists only on {'Linux' if linux else 'macOS'}")
    lines += _bullets("Notes", notes)
    return lines


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1].strip()
    return text


def _tokens(text: str) -> List[str]:
    return [token for token in _SPLIT.split(text) if token and token.lower() not in _FILLER]


def expand(target: str) -> str:
    """What ``@exit:<target>`` puts into the message."""
    text = _unquote(target)
    if not text:
        raise ValueError("no exit code given; try @exit:137, @exit:0xC0000005 or @exit:SIGKILL")
    if len(text) > MAX_TARGET_CHARS:
        raise ValueError(f"the value is {len(text)} characters; up to {MAX_TARGET_CHARS} are read")
    tokens = _tokens(text)
    if not tokens:
        raise ValueError("no exit code given; try @exit:137, @exit:0xC0000005 or @exit:SIGKILL")
    if len(tokens) > MAX_CODES:
        raise ValueError(f"{len(tokens)} values given; up to {MAX_CODES} are explained at once")
    blocks = []
    for token in tokens:
        kind, value = read_value(token)
        blocks.append("\n".join(describe_number(value, token) if kind == "number" else describe_signal(value)))
    return "\n\n".join(blocks)


def summary(text: str) -> str:
    """A one-line preview: ``137 = killed by SIGKILL (128 + 9)``."""
    kind, value = read_value(_unquote(text))
    if kind == "signal":
        line = describe_signal(value)[0]
        return line.replace("Signal ", "", 1) + ": " + SIGNAL_WORDS[value].split(":")[0]
    n = value
    if 129 <= n <= 192:
        name = _linux_name(n - 128)
        verb = "stopped" if name in _STOP else "killed"
        return f"{n} = {verb} by {name} (128 + {n - 128})"
    if 0 <= n <= 255:
        lines = describe_number(n, str(n))
        meaning = lines[1].split(None, 1)[1]
        return f"{n} = {meaning}"
    if -64 <= n <= -1:
        name = _linux_name(-n)
        return f"{n} = killed by {name or f'signal {-n}'} (Python returncode)"
    if -(1 << 31) <= n <= (1 << 32) - 1:
        u = n & 0xFFFFFFFF
        if u in WINDOWS:
            return f"{_hex(u)} = {WINDOWS[u][0]}"
        if u in WINDOWS_EXCEPTIONS:
            return f"{_hex(u)} = unhandled {WINDOWS_EXCEPTIONS[u][0]} exception"
        if u in WINDOWS_SMALL:
            return f"{u} = cmd.exe command not found"
        return f"{n} = a Windows or program-specific code"
    raise ValueError("too large")


def preview(query: str) -> List[Tuple[str, str, str]]:
    """Suggestions for the TUI and desktop app: (inserted text, display, meta)."""
    text = _unquote(query)
    if not text:
        return [(example, summary(example), "example") for example in EXAMPLES]
    tokens = _tokens(text)
    if len(tokens) != 1:
        return []
    try:
        shown = summary(tokens[0])
    except ValueError:
        return []
    return [(tokens[0], shown, "exit code")]
