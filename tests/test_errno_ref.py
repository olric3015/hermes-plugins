"""errno-ref: what an @errno: reference expands to, and the suggestions it offers."""

import asyncio
import errno
import os
import shutil
import socket
import subprocess
import sys
import types

import pytest

# Rare names left out of the tables on purpose (obsolete STREAMS, Linux-only kernel internals).
_UNLISTED = {"ECHRNG", "EL2NSYNC", "EL3HLT", "EL3RST", "ELNRNG", "EUNATCH", "ENOCSI", "EL2HLT", "EBADE", "EBADR",
             "EXFULL", "ENOANO", "EBADRQC", "EBADSLT", "EBFONT", "ENONET", "ENOPKG", "EADV", "ESRMNT", "ECOMM",
             "EDOTDOT", "ENOTUNIQ", "EBADFD", "EREMCHG", "ELIBACC", "ELIBBAD", "ELIBSCN", "ELIBMAX", "ELIBEXEC",
             "ERESTART", "ESTRPIPE", "EUCLEAN", "ENOTNAM", "ENAVAIL", "EISNAM", "EREMOTEIO", "ENOMEDIUM",
             "EMEDIUMTYPE", "ENOKEY", "EKEYEXPIRED", "EKEYREVOKED", "EKEYREJECTED", "ERFKILL", "EHWPOISON",
             "EBADRPC", "ERPCMISMATCH", "EPROGUNAVAIL", "EPROGMISMATCH", "EPROCUNAVAIL", "ENOTCAPABLE",
             "ELAST", "ELOCKUNMAPPED", "ENOTACTIVE"}

LINUX = sys.platform.startswith("linux")
MACOS = sys.platform == "darwin"
WINDOWS = os.name == "nt"


def _row(block, label):
    for line in block.splitlines():
        if line.startswith(f"  {label} "):
            return line[2 + len(label):].strip()
    return None


def _section(block, title):
    lines, inside = [], False
    for line in block.splitlines():
        if not line.startswith(" "):
            inside = line == title
            continue
        if inside:
            lines.append(line.strip().removeprefix("- "))
    return lines


def _blocks(out):
    return out.split("\n\n")


# --- errno names -------------------------------------------------------------------------------------


def test_econnrefused_on_every_system(en):
    out = en.expand("ECONNREFUSED")
    assert out.splitlines()[0] == "ECONNREFUSED: Connection refused"
    assert _row(out, "number") == ("111 on Linux, 61 on macOS, 10061 in Python on Windows "
                                   "(WinError 10061, WSAECONNREFUSED)")
    assert _row(out, "Python") == "ConnectionRefusedError"
    assert _row(out, "Node.js") == 'code "ECONNREFUSED"; errno -111 on Linux, -61 on macOS, -4078 on Windows'
    assert _row(out, "meaning") == "the host answered, but nothing accepts connections on that port"
    assert any("localhost is the container itself" in cause for cause in _section(out, "Common causes"))


def test_same_number_everywhere_is_said_once(en):
    out = en.expand("ENOENT")
    assert _row(out, "number") == "2 on Linux, macOS and Windows"
    assert _row(out, "Node.js") == 'code "ENOENT"; errno -2 on Linux and macOS, -4058 on Windows'
    assert _row(out, "Python") == "FileNotFoundError"


@pytest.mark.parametrize("written", ["enoent", "ENOENT", "UV_ENOENT", "[ENOENT]"])
def test_names_in_any_case_and_wrapping(en, written):
    assert en.expand(written).splitlines()[0] == "ENOENT: No such file or directory"


def test_aliases(en):
    out = en.expand("EWOULDBLOCK")
    assert out.splitlines()[0] == "EWOULDBLOCK: Resource temporarily unavailable"
    assert _row(out, "same as").startswith("EAGAIN")
    assert _row(out, "number") == ("11 on Linux, 35 on macOS, 10035 in Python on Windows "
                                   "(WinError 10035, WSAEWOULDBLOCK)")
    assert _row(en.expand("EDEADLOCK"), "number") == "35 on Linux, 11 on macOS, 36 in Python on Windows"


def test_macos_only_and_linux_only_names(en):
    out = en.expand("EBADARCH")
    assert out.splitlines()[0] == "EBADARCH: Bad CPU type in executable"
    assert _row(out, "number") == "86 on macOS"
    assert "EBADARCH exists only on macOS" in _section(out, "Notes")
    assert "macOS has no ENOTBLK" not in en.expand("ENOTBLK")  # macOS has it too
    assert _row(en.expand("EOPNOTSUPP"), "number") == "95 on Linux, 102 on macOS, 10045 in Python on Windows (WinError 10045, WSAEOPNOTSUPP)"
    assert _row(en.expand("ENOTSUP"), "number") == "95 on Linux, 45 on macOS, 129 in Python on Windows"


def test_name_without_extra_words_has_no_empty_sections(en):
    out = en.expand("ENOSTR")
    assert "Common causes" not in out and "meaning" not in out
    assert _row(out, "Python") == "OSError (no more specific subclass)"


def test_eacces_points_at_eperm(en):
    assert any("EPERM is the other" in note for note in _section(en.expand("EACCES"), "Notes"))


# --- numbers -----------------------------------------------------------------------------------------


def test_111_shows_each_system_then_explains(en):
    out = en.expand("111")
    head = _blocks(out)[0]
    assert head.splitlines()[0] == "Errno 111"
    assert _row(head, "Linux") == "ECONNREFUSED: Connection refused"
    assert _row(head, "macOS") == "no errno with this number"
    assert _row(head, "Windows") == "EIDRM in Python's errno"
    assert _row(head, "WinError") == "as a Windows system error, 111 is ERROR_BUFFER_OVERFLOW"
    assert [b.splitlines()[0] for b in _blocks(out)[1:]] == ["ECONNREFUSED: Connection refused",
                                                             "EIDRM: Identifier removed"]


def test_35_differs_between_linux_and_macos(en):
    out = en.expand("35")
    assert _row(out, "Linux") == "EDEADLK: Resource deadlock avoided"
    assert _row(out, "macOS") == "EAGAIN: Resource temporarily unavailable"
    assert _row(out, "Windows") == "no errno with this number in Python"


def test_same_name_everywhere_gives_one_block(en):
    out = en.expand("13")
    assert len(_blocks(out)) == 2 and _blocks(out)[1].startswith("EACCES: Permission denied")


def test_winsock_number(en):
    out = en.expand("10061")
    assert _row(out, "Windows") == "ECONNREFUSED in Python's errno (a Winsock number)"
    assert _row(out, "WinError") == "as a Windows system error, 10061 is WSAECONNREFUSED"


def test_number_that_is_only_a_winerror(en):
    out = en.expand("11001")
    assert _row(out, "lookup") == "from socket.gaierror on Windows it is EAI_NONAME (a host name lookup)"
    titles = [b.splitlines()[0] for b in _blocks(out)[1:]]
    assert titles == ["EAI_NONAME: Name or service not known (a host name lookup error, from getaddrinfo)",
                      "WinError 11001: WSAHOST_NOT_FOUND"]


def test_unknown_number(en):
    out = en.expand("5000")
    assert _row(out, "Linux") == "no errno with this number"
    assert len(_blocks(out)) == 1


def test_linux_95_is_named_eopnotsupp(en):
    assert _row(en.expand("95"), "Linux") == "EOPNOTSUPP: Operation not supported"


def test_10035_is_ewouldblock_on_windows(en):
    out = en.expand("10035")
    assert _row(out, "Windows") == "EWOULDBLOCK in Python's errno (a Winsock number)"
    assert _blocks(out)[1].startswith("EWOULDBLOCK: ")


def test_macos_lookup_number_is_named(en):
    assert _row(en.expand("8"), "lookup") == ("from socket.gaierror on macOS it is EAI_NONAME instead "
                                             "(a host name lookup)")


def test_wsa_name_that_is_not_listed_as_a_winerror(en):
    assert en.expand("WSAEMSGSIZE").splitlines()[0] == "WinError 10040"


def test_filler_words_in_any_case(en):
    assert en.expand('"ERRNO 13"').startswith("Errno 13")
    assert en.expand('"OS ERROR 2"').startswith("Errno 2")


# --- negative numbers: Node.js and name lookups --------------------------------------------------------


def test_node_windows_number(en):
    out = en.expand("-4058")
    assert _row(out, "Node.js") == "ENOENT on Windows (libuv's number)"
    assert _blocks(out)[1].startswith("ENOENT: No such file or directory")


def test_node_lookup_number_is_enotfound(en):
    out = en.expand("-3008")
    assert _row(out, "Node.js") == 'EAI_NONAME, reported as code "ENOTFOUND" (a host name lookup, any system)'
    gai = _blocks(out)[1]
    assert _row(gai, "Node.js") == 'code "ENOTFOUND" ("getaddrinfo ENOTFOUND <host>"); errno -3008'
    assert _row(gai, "number") == "-2 on Linux, 8 on macOS, 11001 on Windows (Python raises socket.gaierror with it)"


def test_node_only_codes(en):
    assert _row(en.expand("-4095"), "Node.js") == "EOF: end of file (libuv's own code, not an errno)"


def test_minus_two_is_a_lookup_or_a_negated_errno(en):
    out = en.expand("-2")
    assert _row(out, "lookup") == "EAI_NONAME from socket.gaierror on Linux: Name or service not known"
    assert _row(out, "negated") == ("minus an errno, as Node.js and the Linux kernel report it: "
                                    "ENOENT on Linux and macOS")


def test_negated_errno_that_differs(en):
    assert _row(en.expand("-35"), "negated").endswith("EDEADLK on Linux or EAGAIN on macOS")


def test_unknown_negative(en):
    assert _row(en.expand("-999"), "meaning") == "no errno, lookup error or Node.js code has this number"


@pytest.mark.parametrize("written", ["EAI_AGAIN", "eai_again"])
def test_lookup_names(en, written):
    out = en.expand(written)
    assert out.splitlines()[0].startswith("EAI_AGAIN: Temporary failure in name resolution")
    assert _row(out, "number") == "-3 on Linux, 2 on macOS, 11002 on Windows (Python raises socket.gaierror with it)"
    assert _row(out, "Node.js") == 'code "EAI_AGAIN" ("getaddrinfo EAI_AGAIN <host>"); errno -3001'


def test_enotfound_is_eai_noname(en):
    assert en.expand("ENOTFOUND").startswith("EAI_NONAME: Name or service not known")


# --- Windows errors ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("written", ["WinError 32", "[WinError 32]", "winerror:32", "WinError:32", "Windows error 32",
                                     "ERROR_SHARING_VIOLATION"])
def test_winerror_forms(en, written):
    out = en.expand(written)
    assert out.splitlines()[0] == "WinError 32: ERROR_SHARING_VIOLATION"
    assert _row(out, "text") == "The process cannot access the file because it is being used by another process."
    assert _row(out, "Python") == "PermissionError, with errno 13 (EACCES) and winerror 32"
    assert any("OneDrive" in cause for cause in _section(out, "Common causes"))


def test_winsock_winerror_and_wsa_name(en):
    out = en.expand("WSAECONNREFUSED")
    assert out.splitlines()[0] == "WinError 10061: WSAECONNREFUSED"
    assert _row(out, "Python") == "ConnectionRefusedError, with errno 10061 (ECONNREFUSED) and winerror 10061"
    assert _row(en.expand("WinError 10035"), "Python") == ("BlockingIOError, with errno 10035 (EWOULDBLOCK) "
                                                           "and winerror 10035")


def test_winerror_lookup_and_unknown(en):
    assert _row(en.expand("WinError 11001"), "Python") == "socket.gaierror [Errno 11001] getaddrinfo failed"
    out = en.expand("WinError 999")
    assert _row(out, "meaning") == "a Windows system error this plugin does not list"
    assert "`certutil -error 999`" in out


# --- Python exceptions -----------------------------------------------------------------------------------


def test_exception_class(en):
    out = en.expand("PermissionError")
    head = _blocks(out)[0]
    assert _row(head, "errno") == "EACCES, EPERM"
    assert "WinError 32" in _row(head, "Windows")
    assert [b.splitlines()[0] for b in _blocks(out)[1:]] == ["EACCES: Permission denied",
                                                             "EPERM: Operation not permitted"]


# --- pasted error lines ------------------------------------------------------------------------------------


def test_pasted_python_line(en):
    out = en.expand('"[Errno 111] Connection refused"')
    assert out.startswith("Errno 111")


def test_pasted_node_line(en):
    out = en.expand('"connect ECONNREFUSED 127.0.0.1:3000"')
    assert out.startswith("ECONNREFUSED: Connection refused") and len(_blocks(out)) == 1


def test_pasted_lookup_line_puts_the_lookup_first(en):
    out = en.expand('"[Errno 8] nodename nor servname provided, or not known"')
    assert _blocks(out)[1].startswith("EAI_NONAME: ")
    assert _blocks(out)[2].startswith("ENOEXEC: ")
    plain = en.expand("8")
    assert _blocks(plain)[1].startswith("ENOEXEC: ")


def test_pasted_windows_line(en):
    out = en.expand('"[WinError 2] The system cannot find the file specified"')
    assert out.startswith("WinError 2: ERROR_FILE_NOT_FOUND") and len(_blocks(out)) == 1


def test_rust_os_error(en):
    assert en.expand('"No such file or directory (os error 2)"').startswith("Errno 2")


def test_several_values(en):
    out = en.expand('"ENOENT, EACCES and WinError 5"')
    assert [b.splitlines()[0] for b in _blocks(out)] == ["ENOENT: No such file or directory",
                                                        "EACCES: Permission denied",
                                                        "WinError 5: ERROR_ACCESS_DENIED"]


# --- errors and limits ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("target, message", [
    ("", "no error given"),
    ('""', "no error given"),
    ("banana", "'banana' holds no errno, error name or Windows error"),
    ("ECONNREFUSD", "'ECONNREFUSD' is not an errno"),
    ('"connect ECONNREFUSD now"', "'ECONNREFUSD' is not an errno"),
    ("0xC0000005", "is hex; errno values are decimal"),
    ("1234567", "is too large to be an errno"),
    ("100000", "is too large to be an errno"),
    ("9" * 400, "is too large to be an errno"),
    ("NotARealError", "'NotARealError' is not an errno"),
])
def test_errors(en, target, message):
    with pytest.raises(ValueError, match=message.replace("(", r"\(").replace(")", r"\)")):
        en.expand(target)


def test_limits(en):
    with pytest.raises(ValueError, match="11 values given; up to 10"):
        en.expand('"' + " ".join(["2"] * 11) + '"')
    assert en.expand('"' + " ".join(["EIO"] * 10) + '"').count("EIO: Input/output error") == 10
    with pytest.raises(ValueError, match="up to 500 are read"):
        en.expand("2" + " " * 500 + "3")


# --- suggestions -------------------------------------------------------------------------------------------------


def test_preview(en):
    assert en.preview("") == [
        ("ECONNREFUSED", "ECONNREFUSED = Connection refused (111 Linux, 61 macOS, 10061 Windows)", "example"),
        ("111", "111 = ECONNREFUSED on Linux, EIDRM on Windows", "example"),
        ("WinError:32", "WinError 32 = ERROR_SHARING_VIOLATION", "example"),
    ]
    assert en.preview("WinError 5") == [("WinError:5", "WinError 5 = ERROR_ACCESS_DENIED", "errno")]
    assert en.preview("2") == [("2", "2 = ENOENT on Linux, macOS and Windows; EAI_AGAIN in a macOS host name lookup",
                                "errno")]
    assert en.preview("-4058") == [("-4058", "-4058 = ENOENT in Node.js on Windows", "errno")]
    assert en.preview("-3008") == [("-3008", "-3008 = EAI_NONAME in Node.js (code ENOTFOUND)", "errno")]
    assert en.preview("-2") == [("-2", "-2 = EAI_NONAME in a Linux host name lookup; -ENOENT in Node.js on "
                                       "Linux and macOS", "errno")]
    assert en.preview("11001") == [("11001", "11001 = EAI_NONAME in a Windows host name lookup", "errno")]
    assert en.preview("FileNotFoundError") == [("FileNotFoundError", "FileNotFoundError = errno ENOENT", "errno")]
    assert en.preview("5000") == [("5000", "5000 = not a known errno", "errno")]
    assert en.preview("ENOENT EACCES") == [] and en.preview("banana") == [] and en.preview("9" * 9) == []


def test_preview_text_round_trips_through_hermes_parser(en):
    """Hermes reads `@errno:<value>` up to whitespace and drops trailing punctuation; every suggestion
    is a single token without it, and expands to the block the preview described."""
    for query in ("", "111", "WinError 32", "-4058", "ENOENT", "EAI_AGAIN", "PermissionError"):
        for text, _display, _meta in en.preview(query):
            assert " " not in text and text[-1] not in ",.;!?"
            assert en.expand(text)


# --- the tables against the real systems --------------------------------------------------------------


@pytest.mark.skipif(WINDOWS, reason="Linux and macOS errno")
def test_errno_numbers_match_this_system(en):
    table = en.LINUX if LINUX else en.MACOS
    present = [name for name in table if hasattr(errno, name)]
    assert len(present) >= 70, present
    for name in present:
        assert getattr(errno, name) == table[name], name
    # The common errno names this system defines are all listed.
    common = {name for name in dir(errno) if name.startswith("E") and isinstance(getattr(errno, name), int)
              and getattr(errno, name) <= 116}
    assert not common - set(table) - {"EWOULDBLOCK", "EDEADLOCK"} - _UNLISTED, sorted(common - set(table))


@pytest.mark.skipif(not LINUX, reason="glibc's strerror texts")
def test_linux_texts_match_strerror(en):
    for name, number in en.LINUX.items():
        assert os.strerror(number) == en.TEXT[name], name


@pytest.mark.skipif(not MACOS, reason="macOS strerror texts")
def test_macos_only_texts_match_strerror(en):
    for name in set(en.MACOS) - set(en.LINUX):
        assert os.strerror(en.MACOS[name]) == en.TEXT[name], name


@pytest.mark.skipif(not WINDOWS, reason="Python's errno on Windows")
def test_windows_errno_numbers(en):
    for name, number in en.WINDOWS.items():
        assert getattr(errno, name) == number, name
    for name, number in en.WINDOWS_ALIASES.items():
        assert getattr(errno, name) == number, name
    listed = set(en.WINDOWS) | set(en.WINDOWS_ALIASES) | {"EDEADLOCK"}
    missing = {name for name in dir(errno) if name.startswith("E") and isinstance(getattr(errno, name), int)} - listed
    assert not missing, missing


def test_python_exception_classes(en):
    table = en.WINDOWS if WINDOWS else en.LINUX if LINUX else en.MACOS
    checked = 0
    for name, number in table.items():
        expected = en.PYTHON.get(name, "OSError")
        assert type(OSError(number, "x")).__name__ == expected, name
        checked += 1
    assert checked >= 70


@pytest.mark.skipif(not WINDOWS, reason="Windows error mapping")
def test_winerror_python_mapping(en):
    for code, (_name, _text, errno_name) in en.WINERROR.items():
        error = OSError(None, None, None, code)
        assert type(error).__name__ == en.WINERROR_PYTHON.get(code, "OSError"), code
        if errno_name:
            assert errno.errorcode.get(error.errno) in (errno_name, "WSA" + errno_name) or \
                getattr(errno, errno_name) == error.errno, (code, error.errno)
        else:
            assert error.errno == code


@pytest.mark.skipif(not WINDOWS, reason="Windows message table")
def test_winerror_names_and_texts(en):
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.FormatMessageW.argtypes = [wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                                        wintypes.LPWSTR, wintypes.DWORD, ctypes.c_void_p]
    kernel32.FormatMessageW.restype = wintypes.DWORD
    buffer = ctypes.create_unicode_buffer(4096)

    def english(code):
        if not kernel32.FormatMessageW(0x1000 | 0x200, None, code, 0x409, buffer, 4096, None):
            return None
        return " ".join(buffer.value.split())

    if english(2) is None:
        pytest.skip("no English system messages on this machine")
    for code, (_name, text, _errno) in en.WINERROR.items():
        assert english(code) == text, code


def test_lookup_numbers_match_socket(en):
    table = en.GAI_LINUX if LINUX else en.GAI_MACOS if MACOS else en.GAI_WINDOWS
    present = [name for name in table if hasattr(socket, name)]
    assert len(present) >= 3
    for name in present:
        assert getattr(socket, name) == table[name], name


@pytest.mark.skipif(WINDOWS, reason="gai_strerror from the C library")
def test_lookup_texts_match_gai_strerror(en):
    import ctypes

    libc = ctypes.CDLL(None)
    libc.gai_strerror.restype = ctypes.c_char_p
    libc.gai_strerror.argtypes = [ctypes.c_int]
    if LINUX:
        for name, number in en.GAI_LINUX.items():
            assert libc.gai_strerror(number).decode() == en.GAI_TEXT[name], name
    else:
        assert libc.gai_strerror(en.GAI_MACOS["EAI_NONAME"]).decode() == \
            "nodename nor servname provided, or not known"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_node_numbers_match_libuv(en):
    numbers = {}
    if WINDOWS:
        numbers.update({name: value for name, value in en.NODE_WINDOWS.items()})
    else:
        table = en.LINUX if LINUX else en.MACOS
        numbers.update({name: -table[name] for name in en.NODE_WINDOWS if name in table})
    numbers.update(en.GAI_NODE)
    numbers.update({code: number for number, (code, _) in en.NODE_ONLY.items()})
    if LINUX:  # Linux has ENONET as a real errno (64), so libuv gives it as -64 there
        numbers["ENONET"] = -64
    script = ("const util = require('util'); const out = {};"
              "for (const [k, v] of Object.entries(JSON.parse(process.argv[1]))) {"
              "try { out[k] = util.getSystemErrorName(v); } catch (e) { out[k] = 'ERR'; } }"
              "console.log(JSON.stringify(out));")
    import json
    command = ["node", "-e", script, json.dumps(numbers)]
    run = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert run.returncode == 0, run.stderr
    names = json.loads(run.stdout)
    for name, got in names.items():
        assert got == name, (name, numbers[name], got)


def test_every_name_has_a_text(en):
    for name in en.all_names():
        assert name in en.TEXT, name
    for name in list(en.MEANING) + list(en.CAUSES) + list(en.PYTHON) + list(en.NODE_WINDOWS):
        assert name in en.TEXT, name
    for name in en.GAI_LINUX:
        assert name in en.GAI_TEXT


def test_linux_and_macos_agree_below_35_except_eagain(en):
    """The BSD and Linux numberings share 1-34; only 11 differs (EAGAIN on Linux, EDEADLK on macOS)."""
    for name, number in en.LINUX.items():
        if number <= 34 and name != "EAGAIN":
            assert en.MACOS[name] == number, name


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


def test_provider_expands_and_suggests(errno_plugin, hermes_api):
    provider = errno_plugin.make_provider()
    assert isinstance(provider, hermes_api.ContextReferenceProvider)
    assert provider.prefix == "errno" and provider.description
    assert asyncio.run(provider.expand("ENOENT")).startswith("ENOENT: No such file or directory")
    items = asyncio.run(provider.autocomplete("WinError 32", limit=5))
    assert [(i.text, i.display, i.meta) for i in items] == [("WinError:32", "WinError 32 = ERROR_SHARING_VIOLATION",
                                                             "errno")]
    assert len(asyncio.run(provider.autocomplete("", limit=2))) == 2
    with pytest.raises(ValueError, match="no error given"):
        asyncio.run(provider.expand(""))


def test_register_registers_one_context_reference(errno_plugin, hermes_api):
    calls = []

    class Ctx:
        def register_context_reference(self, provider):
            calls.append(provider)

    errno_plugin.register(Ctx())
    assert len(calls) == 1 and calls[0].prefix == "errno"
