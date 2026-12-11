"""exit-ref: what an @exit: reference expands to, and the suggestions it offers."""

import asyncio
import os
import shutil
import signal
import subprocess
import sys
import types

import pytest

LINUX = sys.platform.startswith("linux")
MACOS = sys.platform == "darwin"
WINDOWS = os.name == "nt"


def _row(out, label):
    for line in out.splitlines():
        if line.startswith(f"  {label} "):
            return line[2 + len(label):].strip()
    return None


def _section(out, title):
    lines, inside = [], False
    for line in out.splitlines():
        if not line.startswith(" "):
            inside = line == title
            continue
        if inside:
            lines.append(line.strip().removeprefix("- "))
    return lines


# --- exit statuses 0-255 -----------------------------------------------------------------------------


def test_137_is_sigkill_with_its_causes(ec):
    out = ec.expand("137")
    assert out.splitlines()[0] == "Exit code 137"
    assert _row(out, "meaning") == "killed by signal 9: a shell reports 128 + the signal number"
    assert _row(out, "signal").startswith("SIGKILL (kill): ends the process at once")
    assert _row(out, "shell") == 'bash on Linux prints "Killed"'
    assert "returncode -9" in _row(out, "forms")
    causes = _section(out, "Common causes")
    assert any("OOM killer" in cause for cause in causes)
    assert any("kill -9" in cause for cause in causes)
    notes = _section(out, "Notes")
    assert any("no cleanup handler" in note for note in notes)
    assert any("exit(137) itself" in note for note in notes)


def test_139_is_sigsegv_and_mentions_core_dump(ec):
    out = ec.expand("139")
    assert _row(out, "signal").startswith("SIGSEGV (segmentation fault)")
    assert _row(out, "action") == "ends the process and may write a core dump"
    assert '"(core dumped)" after it when a core file was written' in _row(out, "shell")
    assert "no cleanup handler" not in out


def test_141_is_sigpipe_and_names_pipefail(ec):
    out = ec.expand("141")
    assert _row(out, "signal").startswith("SIGPIPE (broken pipe)")
    assert any("pipefail" in cause for cause in _section(out, "Common causes"))


@pytest.mark.parametrize("code, linux, mac", [
    (138, "SIGUSR1", "SIGBUS"), (135, "SIGBUS", "SIGEMT"), (145, "SIGCHLD", "SIGSTOP"),
    (158, "SIGPWR", "SIGUSR1"), (159, "SIGSYS", "SIGUSR2"),
])
def test_numbers_that_differ_on_macos_name_both(ec, code, linux, mac):
    out = ec.expand(str(code))
    assert _row(out, "signal").startswith(linux)
    assert _row(out, "macOS").startswith(f"signal {code - 128} is {mac}")


def test_same_number_on_both_systems_has_no_macos_row(ec):
    assert _row(ec.expand("143"), "macOS") is None


def test_sigstop_has_no_cleanup_note(ec):
    out = ec.expand("147")
    assert _row(out, "signal").startswith("SIGSTOP")
    assert "no cleanup handler" not in out
    assert "no cleanup handler" in ec.expand("-9")


def test_148_is_a_stopped_job_not_an_exit(ec):
    out = ec.expand("148")
    assert _row(out, "meaning").startswith("stopped by signal 20")
    assert _row(out, "action").startswith("stops (pauses) the process")
    assert any("bash reports 148 for a job stopped this way" in note for note in _section(out, "Notes"))
    assert ec.summary("148") == "148 = stopped by SIGTSTP (128 + 20)"


@pytest.mark.parametrize("code, text", [
    (160, "signal 32 (kept by glibc for its threads)"),
    (161, "signal 33 (kept by glibc for its threads)"),
    (162, "SIGRTMIN+0 on Linux: a real-time signal"),
    (192, "SIGRTMIN+30 on Linux: a real-time signal"),
])
def test_signals_past_31_on_linux(ec, code, text):
    out = ec.expand(str(code))
    assert _row(out, "signal").startswith(text)
    assert _row(out, "macOS") == f"has no signal {code - 128}"


def test_193_and_up_are_program_codes(ec):
    assert _row(ec.expand("200"), "meaning").startswith("a code the program chose itself")
    assert _row(ec.expand("99"), "meaning").startswith("a code the program chose itself")


@pytest.mark.parametrize("code, program, words", [
    (1, "grep", "no line matched"), (1, "pytest", "some tests failed"), (2, "Go", "panic"),
    (2, "Python", "cannot be opened"), (5, "pytest", "no tests were collected"),
    (6, "curl", "resolve the host"), (28, "curl", "timed out"), (101, "Rust", "panic"),
    (124, "GNU timeout", "ran out of time"), (125, "docker run", "Docker itself failed"),
    (126, "shell", "could not be run"), (127, "shell", "command not found"),
    (128, "git", "fatal"), (129, "git", "usage error"), (130, "Python", "KeyboardInterrupt"),
    (255, "ssh", "ssh itself failed"),
])
def test_known_meanings(ec, code, program, words):
    rows = _section(ec.expand(str(code)), "Known meanings")
    assert any(row.startswith(program) and words in row for row in rows), rows


def test_known_meanings_are_aligned(ec):
    out = ec.expand("1")
    lines = out.split("Known meanings\n", 1)[1].splitlines()
    assert len(lines) == len(ec.KNOWN[1])
    starts = {line.index(meaning) for line, (_program, meaning) in zip(lines, ec.KNOWN[1])}
    assert starts == {2 + max(len(program) for program, _ in ec.KNOWN[1]) + 2}


def test_zero_is_success_only(ec):
    assert ec.expand("0") == "Exit code 0\n  meaning   success"


def test_129_shows_sighup_and_git(ec):
    out = ec.expand("129")
    assert _row(out, "signal").startswith("SIGHUP (hangup)")
    assert _section(out, "Known meanings") == ["git  a usage error (an unknown option)"]


@pytest.mark.parametrize("code, name", [(64, "EX_USAGE"), (70, "EX_SOFTWARE"), (75, "EX_TEMPFAIL"),
                                        (78, "EX_CONFIG")])
def test_sysexits(ec, code, name):
    out = ec.expand(str(code))
    assert _row(out, "meaning").startswith(f"{name} in BSD sysexits.h")
    assert any("sysexits.h" in note for note in _section(out, "Notes"))


def test_63_and_79_are_not_sysexits(ec):
    assert "sysexits" not in ec.expand("63") and "sysexits" not in ec.expand("79")


# --- negative codes and signal names --------------------------------------------------------------------


def test_negative_is_a_python_returncode(ec):
    out = ec.expand("-9")
    assert _row(out, "meaning") == "as a returncode from Python's subprocess or asyncio: killed by signal 9"
    assert _row(out, "signal").startswith("SIGKILL")
    assert any("exit(-9) itself instead, a shell sees 247" in note for note in _section(out, "Notes"))


def test_minus_one_and_minus_64(ec):
    assert _row(ec.expand("-1"), "signal").startswith("SIGHUP")
    assert _row(ec.expand("-64"), "signal").startswith("SIGRTMIN+30")


@pytest.mark.parametrize("written", ["SIGKILL", "sigkill", "KILL", "Kill"])
def test_signal_names(ec, written):
    out = ec.expand(written)
    assert out.splitlines()[0] == "Signal SIGKILL (9 on Linux and macOS)"
    assert _row(out, "exit code") == "137 in a shell; returncode -9 in Python's subprocess"


def test_signal_that_differs_lists_both(ec):
    out = ec.expand("SIGUSR1")
    assert out.splitlines()[0] == "Signal SIGUSR1 (10 on Linux, 30 on macOS)"
    assert _row(out, "exit code") == ("138 in a shell on Linux; 158 in a shell on macOS; "
                                      "returncode -10 or -30 in Python's subprocess")


@pytest.mark.parametrize("alias, name", [("SIGIOT", "SIGABRT"), ("SIGPOLL", "SIGIO"), ("cld", "SIGCHLD")])
def test_signal_aliases(ec, alias, name):
    assert ec.expand(alias).splitlines()[0].startswith(f"Signal {name} ")


@pytest.mark.parametrize("name, only", [("SIGPWR", "Linux"), ("SIGSTKFLT", "Linux"), ("SIGINFO", "macOS"),
                                        ("SIGEMT", "macOS")])
def test_signal_on_one_system(ec, name, only):
    assert f"{name} exists only on {only}" in _section(ec.expand(name), "Notes")


# --- Windows -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("written", ["0xC0000005", "0xc0000005", "3221225477", "-1073741819"])
def test_access_violation_in_every_form(ec, written):
    out = ec.expand(written)
    assert ", a Windows exit code" in out.splitlines()[0]
    assert _row(out, "meaning").startswith("STATUS_ACCESS_VIOLATION: access violation")
    assert _row(out, "forms") == "0xC0000005 = 3221225477 = -1073741819 (signed)"
    assert "low 8 bits" not in out


def test_hex_title_shows_decimal(ec):
    assert ec.expand("0xC0000409").splitlines()[0] == "Exit code 0xC0000409 (3221226505), a Windows exit code"
    assert ec.expand("0x89").splitlines()[0] == "Exit code 0x89 (137)"


def test_unknown_ntstatus_error_points_to_certutil(ec):
    out = ec.expand("0xC0001234")
    assert _row(out, "meaning").startswith("a Windows NTSTATUS error")
    assert "`certutil -error 0xC0001234` on Windows prints its name and text" in _section(out, "Notes")


def test_runtime_exception_codes(ec):
    assert "unhandled .NET exception" in _row(ec.expand("0xE0434352"), "meaning")
    assert "unhandled C++ exception" in _row(ec.expand("0xE06D7363"), "meaning")
    assert _row(ec.expand("0xE0001234"), "meaning").startswith("an exception code a program or runtime raised")


def test_warning_and_information_statuses(ec):
    assert _row(ec.expand("0x80000003"), "meaning").startswith("STATUS_BREAKPOINT")
    assert _row(ec.expand("0x80001234"), "meaning").startswith("an NTSTATUS warning or information value")
    out = ec.expand("0x40001234")
    assert _row(out, "meaning").startswith("an NTSTATUS warning or information value")
    assert "`certutil -error 0x40001234` on Windows prints its name and text" in _section(out, "Notes")


def test_9009_and_small_program_codes(ec):
    out = ec.expand("9009")
    assert "is not recognized as an internal or external command" in _row(out, "meaning")
    assert any("shows as 49" in note for note in _section(out, "Notes"))
    out = ec.expand("300")
    assert _row(out, "forms") is None
    assert _row(ec.expand("70000"), "forms") == "0x00011170"
    assert _row(out, "meaning").startswith("a code the program chose itself; Windows exit codes are 32 bits")
    assert _section(out, "Notes") == [
        "on Linux and macOS a process cannot return this: only the low 8 bits reach the parent, so exit(300) "
        "shows as 44"]


def test_raw_wait_status(ec):
    notes = _section(ec.expand("256"), "Notes")
    assert any("os.system" in note and "exit code 1" in note for note in notes)
    assert not any("os.system" in note for note in _section(ec.expand("257"), "Notes"))
    assert any("exit code 255" in note for note in _section(ec.expand("65280"), "Notes"))


@pytest.mark.parametrize("written", ["4294967296", "-2147483649", "0x100000000"])
def test_beyond_32_bits(ec, written):
    with pytest.raises(ValueError, match="does not fit in 32 bits"):
        ec.expand(written)


def test_32_bit_edges(ec):
    assert "0xFFFFFFFF = 4294967295 = -1 (signed)" in ec.expand("4294967295")
    assert "0x80000000 = 2147483648 = -2147483648 (signed)" in ec.expand("-2147483648")


# --- parsing --------------------------------------------------------------------------------------------


def test_several_codes_and_filler_words(ec):
    out = ec.expand('"exit code 137, status 139"')
    blocks = out.split("\n\n")
    assert [block.splitlines()[0] for block in blocks] == ["Exit code 137", "Exit code 139"]
    assert ec.expand("rc=127").splitlines()[0] == "Exit code 127"
    assert ec.expand("exit:0").splitlines()[0] == "Exit code 0"


def test_mixed_codes_and_signals(ec):
    titles = [block.splitlines()[0] for block in ec.expand('"1 SIGTERM 0xC000013A"').split("\n\n")]
    assert titles == ["Exit code 1", "Signal SIGTERM (15 on Linux and macOS)",
                      "Exit code 0xC000013A (3221225786), a Windows exit code"]


@pytest.mark.parametrize("target, message", [
    ("", "no exit code given"), ('""', "no exit code given"), ("exit code", "no exit code given"),
    ("banana", "is not an exit code or a signal name"), ("0xZZ", "hex needs only 0-9 and a-f"),
    ("SIGFOO", "is not an exit code or a signal name"), ("1.5", "is not an exit code"),
    ("9" * 21, "too long to be an exit code"), ('"137', "is not an exit code"),
    ("C0000005", r"looks like a hex code; write it with 0x in front: 0xC0000005"),
    ("deadbeef", r"write it with 0x in front: 0xDEADBEEF"),
])
def test_errors(ec, target, message):
    with pytest.raises(ValueError, match=message):
        ec.expand(target)


def test_limits(ec):
    with pytest.raises(ValueError, match="11 values given; up to 10"):
        ec.expand('"' + " ".join(["1"] * 11) + '"')
    assert len(ec.expand('"' + " ".join(["1"] * 10) + '"').split("\n\n")) == 10
    with pytest.raises(ValueError, match="up to 200 are read"):
        ec.expand("1" + " " * 200 + "2")


# --- suggestions -------------------------------------------------------------------------------------------


def test_preview(ec):
    assert ec.preview("") == [
        ("137", "137 = killed by SIGKILL (128 + 9)", "example"),
        ("127", "127 = command not found", "example"),
        ("0xC0000005", "0xC0000005 = STATUS_ACCESS_VIOLATION", "example"),
    ]
    assert ec.preview("-1073741819") == [("-1073741819", "0xC0000005 = STATUS_ACCESS_VIOLATION", "exit code")]
    assert ec.preview("-9") == [("-9", "-9 = killed by SIGKILL (Python returncode)", "exit code")]
    assert ec.preview("segv") == [("segv", "SIGSEGV (11 on Linux and macOS): segmentation fault", "exit code")]
    assert ec.preview("0xE0434352") == [("0xE0434352", "0xE0434352 = unhandled .NET exception", "exit code")]
    assert ec.preview("9009") == [("9009", "9009 = cmd.exe command not found", "exit code")]
    assert ec.preview("300") == [("300", "300 = a Windows or program-specific code", "exit code")]
    assert ec.preview("137 139") == [] and ec.preview("banana") == [] and ec.preview("1" * 30) == []


def test_preview_text_round_trips_through_hermes_parser(ec):
    """Hermes reads `@exit:<value>` up to whitespace and drops trailing punctuation; every suggestion
    is a single token without it."""
    for query in ("", "137", "-9", "0xC0000005", "sigkill", "9009"):
        for text, _display, _meta in ec.preview(query):
            assert " " not in text and text[-1] not in ",.;!?"


# --- the tables against the real systems --------------------------------------------------------------


def _names_by_number():
    """Every SIG* name this system's signal module defines, by number (aliases like SIGIOT included)."""
    names = {}
    for name in dir(signal):
        value = getattr(signal, name)
        if name.startswith("SIG") and not name.startswith("SIG_") and isinstance(value, int):
            names.setdefault(int(value), set()).add(name)
    return names


def _assert_table_matches_system(table):
    system = _names_by_number()
    assert set(range(1, 32)) <= set(system)
    for number in range(1, 32):
        assert table[number] in system[number], (number, table[number], system[number])
    for name, number in ((name, n) for n, names in system.items() for name in names if n < 32):
        canonical = {"SIGIOT": "SIGABRT", "SIGPOLL": "SIGIO", "SIGCLD": "SIGCHLD"}.get(name, name)
        assert table[number] == canonical or name not in (set(table.values()) | {"SIGIOT", "SIGPOLL", "SIGCLD"})


@pytest.mark.skipif(not LINUX, reason="Linux signal numbers")
def test_linux_signal_numbers_match_the_signal_module(ec):
    _assert_table_matches_system(ec.LINUX_SIGNALS)
    assert signal.SIGRTMIN == ec.LINUX_RTMIN and signal.SIGRTMAX == 64


@pytest.mark.skipif(not LINUX, reason="glibc's strsignal texts")
def test_linux_shell_texts_match_strsignal(ec):
    assert {name: signal.strsignal(getattr(signal, name)) for name in ec.LINUX_TEXT} == ec.LINUX_TEXT


@pytest.mark.skipif(not MACOS, reason="macOS signal numbers")
def test_macos_signal_numbers_match_the_signal_module(ec):
    _assert_table_matches_system(ec.MACOS_SIGNALS)


@pytest.mark.skipif(WINDOWS, reason="sysexits.h is a Unix header")
def test_sysexits_match_os_constants(ec):
    assert {getattr(os, name): name for name, _ in ec.SYSEXITS.values()} == {
        code: name for code, (name, _) in ec.SYSEXITS.items()}


def test_every_signal_name_has_words(ec):
    names = set(ec.LINUX_SIGNALS.values()) | set(ec.MACOS_SIGNALS.values())
    assert names == set(ec.SIGNAL_WORDS)
    assert set(ec.LINUX_TEXT) == set(ec.LINUX_SIGNALS.values())
    assert set(ec.SIGNAL_CAUSES) <= names


@pytest.mark.skipif(WINDOWS or not shutil.which("sh"), reason="needs a POSIX shell")
@pytest.mark.parametrize("name", ["SIGHUP", "SIGINT", "SIGABRT", "SIGKILL", "SIGSEGV", "SIGPIPE", "SIGTERM",
                                  "SIGUSR1", "SIGBUS", "SIGALRM"])
def test_a_real_shell_reports_128_plus_the_signal(ec, name):
    number = int(getattr(signal, name))
    inner = subprocess.run(["sh", "-c", f"kill -{name[3:]} $$"], capture_output=True)
    assert inner.returncode == -number
    outer = subprocess.run(["sh", "-c", f"sh -c 'kill -{name[3:]} $$'; echo $?"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace")
    status = int(outer.stdout.strip())
    assert status == 128 + number
    expected = name if (ec.LINUX_SIGNALS if LINUX else ec.MACOS_SIGNALS).get(number) == name else None
    if expected and LINUX:
        assert _row(ec.expand(str(status)), "signal").startswith(name)
        assert _row(ec.expand(str(-number)), "signal").startswith(name)
    elif expected:
        assert (_row(ec.expand(str(status)), "macOS") or "").startswith(f"signal {number} is {name}") or \
            _row(ec.expand(str(status)), "signal").startswith(name)


@pytest.mark.skipif(WINDOWS or not shutil.which("sh"), reason="needs a POSIX shell")
def test_a_real_shell_gives_126_and_127(ec, tmp_path):
    script = tmp_path / "not_executable.sh"
    script.write_text("echo hi\n", encoding="utf-8")
    script.chmod(0o644)
    assert subprocess.run(["sh", "-c", str(script)], capture_output=True).returncode == 126
    assert subprocess.run(["sh", "-c", "no_such_command_exit_ref"], capture_output=True).returncode == 127
    assert _row(ec.expand("126"), "meaning") == "the command was found but could not be run"
    assert _row(ec.expand("127"), "meaning") == "command not found"


@pytest.mark.parametrize("code", ["raise ValueError", "import sys; sys.exit('message')"])
def test_python_failures_end_with_1(ec, code):
    assert subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 1
    assert any(row.startswith("Python") for row in _section(ec.expand("1"), "Known meanings"))


def test_python_missing_script_ends_with_2(ec, tmp_path):
    assert subprocess.run([sys.executable, str(tmp_path / "missing.py")], capture_output=True).returncode == 2


def test_python_keyboard_interrupt(ec):
    code = subprocess.run([sys.executable, "-c", "raise KeyboardInterrupt"], capture_output=True).returncode
    if WINDOWS:
        assert code & 0xFFFFFFFF == 0xC000013A
        assert any("KeyboardInterrupt" in cause for cause in _section(ec.expand(str(code)), "Common causes"))
    else:
        assert code == -signal.SIGINT
        assert any(row.startswith("Python") for row in _section(ec.expand("130"), "Known meanings"))


@pytest.mark.skipif(not WINDOWS, reason="Windows exit codes")
def test_python_abort_on_windows_is_a_fast_fail(ec):
    code = subprocess.run([sys.executable, "-c", "import os; os.abort()"], capture_output=True).returncode
    assert code & 0xFFFFFFFF == 0xC0000409
    assert any("os.abort()" in cause for cause in _section(ec.expand(str(code)), "Common causes"))


@pytest.mark.skipif(not WINDOWS, reason="Windows exit codes")
def test_cmd_command_not_found_on_windows(ec):
    assert subprocess.run(["cmd", "/c", "no_such_command_exit_ref & exit"], capture_output=True).returncode == 9009
    assert subprocess.run(["cmd", "/c", "no_such_command_exit_ref"], capture_output=True).returncode == 1


@pytest.mark.skipif(not WINDOWS, reason="Windows exit codes")
def test_popen_kill_on_windows_leaves_1(ec):
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    process.kill()
    assert process.wait(timeout=30) == 1


@pytest.mark.skipif(not WINDOWS, reason="ntdll message table")
def test_windows_statuses_are_real_ntstatus_values(ec):
    """Every listed status has a message in ntdll and maps to the expected Win32 error; the two runtime
    exception codes are not NTSTATUS values at all."""
    import ctypes
    from ctypes import wintypes

    ntdll = ctypes.WinDLL("ntdll")
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.FormatMessageW.argtypes = [wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                        wintypes.LPWSTR, wintypes.DWORD, ctypes.c_void_p]
    kernel32.FormatMessageW.restype = wintypes.DWORD
    ntdll.RtlNtStatusToDosError.argtypes = [wintypes.LONG]
    ntdll.RtlNtStatusToDosError.restype = wintypes.ULONG
    buffer = ctypes.create_unicode_buffer(2048)

    def has_message(status):
        return kernel32.FormatMessageW(0x800 | 0x200, ntdll._handle, status, 0, buffer, 2048, None) > 0

    for status in ec.WINDOWS:
        assert has_message(status), hex(status)
    for status in ec.WINDOWS_EXCEPTIONS:
        assert not has_message(status), hex(status)
    win32 = {0xC0000005: 998, 0xC00000FD: 1001, 0xC0000135: 126, 0xC0000139: 127, 0xC000007B: 193,
             0xC0000017: 8, 0xC0000022: 5, 0xC0000142: 1114, 0xC0000374: 1359}
    for status, error in win32.items():
        assert ntdll.RtlNtStatusToDosError(status - (1 << 32)) == error, hex(status)


# --- the plugin entry point -----------------------------------------------------------------------------------


@pytest.fixture
def hermes_api(monkeypatch):
    """Stand-ins for the two classes the plugin takes from agent.context_references."""
    module = types.ModuleType("agent.context_references")

    class ContextCompletionItem:
        def __init__(self, text, display="", meta=""):
            self.text, self.display, self.meta = text, display or text, meta

    class ContextReferenceProvider:
        prefix = ""
        description = ""

    module.ContextCompletionItem = ContextCompletionItem
    module.ContextReferenceProvider = ContextReferenceProvider
    monkeypatch.setitem(sys.modules, "agent", types.ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.context_references", module)
    return module


def test_provider_expands_and_suggests(exit_plugin, hermes_api):
    provider = exit_plugin.make_provider()
    assert isinstance(provider, hermes_api.ContextReferenceProvider)
    assert provider.prefix == "exit" and provider.description
    out = asyncio.run(provider.expand("127"))
    assert "  meaning   command not found" in out
    items = asyncio.run(provider.autocomplete("137", limit=5))
    assert [(i.text, i.display, i.meta) for i in items] == [("137", "137 = killed by SIGKILL (128 + 9)",
                                                             "exit code")]
    assert len(asyncio.run(provider.autocomplete("", limit=2))) == 2
    with pytest.raises(ValueError, match="no exit code given"):
        asyncio.run(provider.expand(""))


def test_register_registers_one_context_reference(exit_plugin, hermes_api):
    calls = []

    class Ctx:
        def register_context_reference(self, provider):
            calls.append(provider)

    exit_plugin.register(Ctx())
    assert len(calls) == 1 and calls[0].prefix == "exit"
