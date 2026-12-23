"""Error numbers for ``@errno:``: what an errno, a Windows error or a Node.js error code means. Nothing runs.

Standard library only (``re``): nothing here imports Hermes, so it runs unchanged under the admission
probe and in unit tests. The numbers and texts are written out here by hand for Linux, macOS and
Windows, not read from the ``errno`` module of the machine running Hermes (an error message often
comes from another system), so the tests can hold them against the real ``errno``, ``os.strerror``,
``socket`` and Node.js on each system as an independent check.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

MAX_TARGET_CHARS = 500
MAX_VALUES = 10

EXAMPLES = ("ECONNREFUSED", "111", "WinError 32")

# errno numbers on Linux (the generic numbering used on x86, ARM and RISC-V).
LINUX: Dict[str, int] = {
    "EPERM": 1, "ENOENT": 2, "ESRCH": 3, "EINTR": 4, "EIO": 5, "ENXIO": 6, "E2BIG": 7, "ENOEXEC": 8,
    "EBADF": 9, "ECHILD": 10, "EAGAIN": 11, "ENOMEM": 12, "EACCES": 13, "EFAULT": 14, "ENOTBLK": 15,
    "EBUSY": 16, "EEXIST": 17, "EXDEV": 18, "ENODEV": 19, "ENOTDIR": 20, "EISDIR": 21, "EINVAL": 22,
    "ENFILE": 23, "EMFILE": 24, "ENOTTY": 25, "ETXTBSY": 26, "EFBIG": 27, "ENOSPC": 28, "ESPIPE": 29,
    "EROFS": 30, "EMLINK": 31, "EPIPE": 32, "EDOM": 33, "ERANGE": 34, "EDEADLK": 35, "ENAMETOOLONG": 36,
    "ENOLCK": 37, "ENOSYS": 38, "ENOTEMPTY": 39, "ELOOP": 40, "ENOMSG": 42, "EIDRM": 43, "ENOSTR": 60,
    "ENODATA": 61, "ETIME": 62, "ENOSR": 63, "EREMOTE": 66, "ENOLINK": 67, "EPROTO": 71, "EMULTIHOP": 72,
    "EBADMSG": 74, "EOVERFLOW": 75, "EILSEQ": 84, "EUSERS": 87, "ENOTSOCK": 88, "EDESTADDRREQ": 89,
    "EMSGSIZE": 90, "EPROTOTYPE": 91, "ENOPROTOOPT": 92, "EPROTONOSUPPORT": 93, "ESOCKTNOSUPPORT": 94,
    "EOPNOTSUPP": 95, "ENOTSUP": 95, "EPFNOSUPPORT": 96, "EAFNOSUPPORT": 97, "EADDRINUSE": 98, "EADDRNOTAVAIL": 99,
    "ENETDOWN": 100, "ENETUNREACH": 101, "ENETRESET": 102, "ECONNABORTED": 103, "ECONNRESET": 104,
    "ENOBUFS": 105, "EISCONN": 106, "ENOTCONN": 107, "ESHUTDOWN": 108, "ETOOMANYREFS": 109,
    "ETIMEDOUT": 110, "ECONNREFUSED": 111, "EHOSTDOWN": 112, "EHOSTUNREACH": 113, "EALREADY": 114,
    "EINPROGRESS": 115, "ESTALE": 116, "EDQUOT": 122, "ECANCELED": 125, "EOWNERDEAD": 130,
    "ENOTRECOVERABLE": 131,
}

# errno numbers on macOS (BSD numbering: the same up to 34, then different).
MACOS: Dict[str, int] = {
    "EPERM": 1, "ENOENT": 2, "ESRCH": 3, "EINTR": 4, "EIO": 5, "ENXIO": 6, "E2BIG": 7, "ENOEXEC": 8,
    "EBADF": 9, "ECHILD": 10, "EDEADLK": 11, "ENOMEM": 12, "EACCES": 13, "EFAULT": 14, "ENOTBLK": 15,
    "EBUSY": 16, "EEXIST": 17, "EXDEV": 18, "ENODEV": 19, "ENOTDIR": 20, "EISDIR": 21, "EINVAL": 22,
    "ENFILE": 23, "EMFILE": 24, "ENOTTY": 25, "ETXTBSY": 26, "EFBIG": 27, "ENOSPC": 28, "ESPIPE": 29,
    "EROFS": 30, "EMLINK": 31, "EPIPE": 32, "EDOM": 33, "ERANGE": 34, "EAGAIN": 35, "EINPROGRESS": 36,
    "EALREADY": 37, "ENOTSOCK": 38, "EDESTADDRREQ": 39, "EMSGSIZE": 40, "EPROTOTYPE": 41,
    "ENOPROTOOPT": 42, "EPROTONOSUPPORT": 43, "ESOCKTNOSUPPORT": 44, "ENOTSUP": 45, "EPFNOSUPPORT": 46,
    "EAFNOSUPPORT": 47, "EADDRINUSE": 48, "EADDRNOTAVAIL": 49, "ENETDOWN": 50, "ENETUNREACH": 51,
    "ENETRESET": 52, "ECONNABORTED": 53, "ECONNRESET": 54, "ENOBUFS": 55, "EISCONN": 56, "ENOTCONN": 57,
    "ESHUTDOWN": 58, "ETOOMANYREFS": 59, "ETIMEDOUT": 60, "ECONNREFUSED": 61, "ELOOP": 62,
    "ENAMETOOLONG": 63, "EHOSTDOWN": 64, "EHOSTUNREACH": 65, "ENOTEMPTY": 66, "EPROCLIM": 67,
    "EUSERS": 68, "EDQUOT": 69, "ESTALE": 70, "EREMOTE": 71, "ENOLCK": 77, "ENOSYS": 78, "EFTYPE": 79,
    "EAUTH": 80, "ENEEDAUTH": 81, "EPWROFF": 82, "EDEVERR": 83, "EOVERFLOW": 84, "EBADEXEC": 85,
    "EBADARCH": 86, "ESHLIBVERS": 87, "EBADMACHO": 88, "ECANCELED": 89, "EIDRM": 90, "ENOMSG": 91,
    "EILSEQ": 92, "ENOATTR": 93, "EBADMSG": 94, "EMULTIHOP": 95, "ENODATA": 96, "ENOLINK": 97,
    "ENOSR": 98, "ENOSTR": 99, "EPROTO": 100, "ETIME": 101, "EOPNOTSUPP": 102, "ENOPOLICY": 103,
    "ENOTRECOVERABLE": 104, "EOWNERDEAD": 105, "EQFULL": 106,
}

# errno numbers as Python reports them on Windows: the C runtime's numbers for file errors, and the
# Winsock numbers (WSAE...) for socket errors.
WINDOWS: Dict[str, int] = {
    "EPERM": 1, "ENOENT": 2, "ESRCH": 3, "EINTR": 4, "EIO": 5, "ENXIO": 6, "E2BIG": 7, "ENOEXEC": 8,
    "EBADF": 9, "ECHILD": 10, "EAGAIN": 11, "ENOMEM": 12, "EACCES": 13, "EFAULT": 14, "EBUSY": 16,
    "EEXIST": 17, "EXDEV": 18, "ENODEV": 19, "ENOTDIR": 20, "EISDIR": 21, "EINVAL": 22, "ENFILE": 23,
    "EMFILE": 24, "ENOTTY": 25, "EFBIG": 27, "ENOSPC": 28, "ESPIPE": 29, "EROFS": 30, "EMLINK": 31,
    "EPIPE": 32, "EDOM": 33, "ERANGE": 34, "EDEADLK": 36, "ENAMETOOLONG": 38, "ENOLCK": 39,
    "ENOSYS": 40, "ENOTEMPTY": 41, "EILSEQ": 42, "EBADMSG": 104, "ECANCELED": 105, "EIDRM": 111,
    "ENODATA": 120, "ENOLINK": 121, "ENOMSG": 122, "ENOSR": 124, "ENOSTR": 125, "ENOTRECOVERABLE": 127,
    "ENOTSUP": 129, "EOVERFLOW": 132, "EOWNERDEAD": 133, "EPROTO": 134, "ETIME": 137, "ETXTBSY": 139,
    "EINPROGRESS": 10036, "EALREADY": 10037, "ENOTSOCK": 10038, "EDESTADDRREQ": 10039,
    "EMSGSIZE": 10040, "EPROTOTYPE": 10041, "ENOPROTOOPT": 10042, "EPROTONOSUPPORT": 10043,
    "ESOCKTNOSUPPORT": 10044, "EOPNOTSUPP": 10045, "EPFNOSUPPORT": 10046, "EAFNOSUPPORT": 10047,
    "EADDRINUSE": 10048, "EADDRNOTAVAIL": 10049, "ENETDOWN": 10050, "ENETUNREACH": 10051,
    "ENETRESET": 10052, "ECONNABORTED": 10053, "ECONNRESET": 10054, "ENOBUFS": 10055, "EISCONN": 10056,
    "ENOTCONN": 10057, "ESHUTDOWN": 10058, "ETOOMANYREFS": 10059, "ETIMEDOUT": 10060,
    "ECONNREFUSED": 10061, "ELOOP": 10062, "EHOSTDOWN": 10064, "EHOSTUNREACH": 10065, "EUSERS": 10068,
    "EDQUOT": 10069, "ESTALE": 10070, "EREMOTE": 10071,
}
# The second name some systems give the same number.
ALIASES = {"EWOULDBLOCK": "EAGAIN", "EDEADLOCK": "EDEADLK"}
WINDOWS_ALIASES = {"EWOULDBLOCK": 10035}  # not EAGAIN on Windows: a Winsock number of its own

# What strerror() says: glibc's text on Linux; for names only macOS has, macOS's text.
TEXT: Dict[str, str] = {
    "EPERM": "Operation not permitted", "ENOENT": "No such file or directory", "ESRCH": "No such process",
    "EINTR": "Interrupted system call", "EIO": "Input/output error", "ENXIO": "No such device or address",
    "E2BIG": "Argument list too long", "ENOEXEC": "Exec format error", "EBADF": "Bad file descriptor",
    "ECHILD": "No child processes", "EAGAIN": "Resource temporarily unavailable",
    "ENOMEM": "Cannot allocate memory", "EACCES": "Permission denied", "EFAULT": "Bad address",
    "ENOTBLK": "Block device required", "EBUSY": "Device or resource busy", "EEXIST": "File exists",
    "EXDEV": "Invalid cross-device link", "ENODEV": "No such device", "ENOTDIR": "Not a directory",
    "EISDIR": "Is a directory", "EINVAL": "Invalid argument", "ENFILE": "Too many open files in system",
    "EMFILE": "Too many open files", "ENOTTY": "Inappropriate ioctl for device", "ETXTBSY": "Text file busy",
    "EFBIG": "File too large", "ENOSPC": "No space left on device", "ESPIPE": "Illegal seek",
    "EROFS": "Read-only file system", "EMLINK": "Too many links", "EPIPE": "Broken pipe",
    "EDOM": "Numerical argument out of domain", "ERANGE": "Numerical result out of range",
    "EDEADLK": "Resource deadlock avoided", "ENAMETOOLONG": "File name too long",
    "ENOLCK": "No locks available", "ENOSYS": "Function not implemented", "ENOTEMPTY": "Directory not empty",
    "ELOOP": "Too many levels of symbolic links", "ENOMSG": "No message of desired type",
    "EIDRM": "Identifier removed", "ENOSTR": "Device not a stream", "ENODATA": "No data available",
    "ETIME": "Timer expired", "ENOSR": "Out of streams resources", "EREMOTE": "Object is remote",
    "ENOLINK": "Link has been severed", "EPROTO": "Protocol error", "EMULTIHOP": "Multihop attempted",
    "EBADMSG": "Bad message", "EOVERFLOW": "Value too large for defined data type",
    "EILSEQ": "Invalid or incomplete multibyte or wide character", "EUSERS": "Too many users",
    "ENOTSOCK": "Socket operation on non-socket", "EDESTADDRREQ": "Destination address required",
    "EMSGSIZE": "Message too long", "EPROTOTYPE": "Protocol wrong type for socket",
    "ENOPROTOOPT": "Protocol not available", "EPROTONOSUPPORT": "Protocol not supported",
    "ESOCKTNOSUPPORT": "Socket type not supported", "EOPNOTSUPP": "Operation not supported",
    "ENOTSUP": "Operation not supported", "EPFNOSUPPORT": "Protocol family not supported",
    "EAFNOSUPPORT": "Address family not supported by protocol", "EADDRINUSE": "Address already in use",
    "EADDRNOTAVAIL": "Cannot assign requested address", "ENETDOWN": "Network is down",
    "ENETUNREACH": "Network is unreachable", "ENETRESET": "Network dropped connection on reset",
    "ECONNABORTED": "Software caused connection abort", "ECONNRESET": "Connection reset by peer",
    "ENOBUFS": "No buffer space available", "EISCONN": "Transport endpoint is already connected",
    "ENOTCONN": "Transport endpoint is not connected",
    "ESHUTDOWN": "Cannot send after transport endpoint shutdown",
    "ETOOMANYREFS": "Too many references: cannot splice", "ETIMEDOUT": "Connection timed out",
    "ECONNREFUSED": "Connection refused", "EHOSTDOWN": "Host is down", "EHOSTUNREACH": "No route to host",
    "EALREADY": "Operation already in progress", "EINPROGRESS": "Operation now in progress",
    "ESTALE": "Stale file handle", "EDQUOT": "Disk quota exceeded", "ECANCELED": "Operation canceled",
    "EOWNERDEAD": "Owner died", "ENOTRECOVERABLE": "State not recoverable",
    # macOS only
    "EPROCLIM": "Too many processes", "EFTYPE": "Inappropriate file type or format",
    "EAUTH": "Authentication error", "ENEEDAUTH": "Need authenticator", "EPWROFF": "Device power is off",
    "EDEVERR": "Device error", "EBADEXEC": "Bad executable (or shared library)",
    "EBADARCH": "Bad CPU type in executable", "ESHLIBVERS": "Shared library version mismatch",
    "EBADMACHO": "Malformed Mach-o file", "ENOATTR": "Attribute not found", "ENOPOLICY": "Policy not found",
    "EQFULL": "Interface output queue is full",
}

# The OSError subclass Python raises for the errno (PEP 3151).
PYTHON: Dict[str, str] = {
    "EAGAIN": "BlockingIOError", "EALREADY": "BlockingIOError", "EINPROGRESS": "BlockingIOError",
    "ECHILD": "ChildProcessError", "EPIPE": "BrokenPipeError", "ESHUTDOWN": "BrokenPipeError",
    "ECONNABORTED": "ConnectionAbortedError", "ECONNREFUSED": "ConnectionRefusedError",
    "ECONNRESET": "ConnectionResetError", "EEXIST": "FileExistsError", "ENOENT": "FileNotFoundError",
    "EINTR": "InterruptedError", "EISDIR": "IsADirectoryError", "ENOTDIR": "NotADirectoryError",
    "EACCES": "PermissionError", "EPERM": "PermissionError", "ESRCH": "ProcessLookupError",
    "ETIMEDOUT": "TimeoutError",
}

# Node.js (libuv) on Windows: its own negative numbers. On Linux and macOS err.errno is minus the errno.
NODE_WINDOWS: Dict[str, int] = {
    "E2BIG": -4093, "EACCES": -4092, "EADDRINUSE": -4091, "EADDRNOTAVAIL": -4090, "EAFNOSUPPORT": -4089,
    "EAGAIN": -4088, "EALREADY": -4084, "EBADF": -4083, "EBUSY": -4082, "ECANCELED": -4081,
    "ECONNABORTED": -4079, "ECONNREFUSED": -4078, "ECONNRESET": -4077, "EDESTADDRREQ": -4076,
    "EEXIST": -4075, "EFAULT": -4074, "EHOSTUNREACH": -4073, "EINTR": -4072, "EINVAL": -4071,
    "EIO": -4070, "EISCONN": -4069, "EISDIR": -4068, "ELOOP": -4067, "EMFILE": -4066, "EMSGSIZE": -4065,
    "ENAMETOOLONG": -4064, "ENETDOWN": -4063, "ENETUNREACH": -4062, "ENFILE": -4061, "ENOBUFS": -4060,
    "ENODEV": -4059, "ENOENT": -4058, "ENOMEM": -4057, "ENOSPC": -4055, "ENOSYS": -4054,
    "ENOTCONN": -4053, "ENOTDIR": -4052, "ENOTEMPTY": -4051, "ENOTSOCK": -4050, "ENOTSUP": -4049,
    "EPERM": -4048, "EPIPE": -4047, "EPROTO": -4046, "EPROTONOSUPPORT": -4045, "EPROTOTYPE": -4044,
    "EROFS": -4043, "ESHUTDOWN": -4042, "ESPIPE": -4041, "ESRCH": -4040, "ETIMEDOUT": -4039,
    "ETXTBSY": -4038, "EXDEV": -4037, "EFBIG": -4036, "ENOPROTOOPT": -4035, "ERANGE": -4034,
    "ENXIO": -4033, "EMLINK": -4032, "EHOSTDOWN": -4031, "ENOTTY": -4029, "EILSEQ": -4027,
    "EOVERFLOW": -4026,
}
NODE_ONLY: Dict[int, Tuple[str, str]] = {
    -4095: ("EOF", "end of file (libuv's own code, not an errno)"),
    -4080: ("ECHARSET", "invalid Unicode character (libuv's own code)"),
    -4056: ("ENONET", "machine is not on the network (libuv's code on Windows and macOS; Linux has it as "
                      "errno 64, so Node.js reports -64 there)"),
}

# Name lookups (getaddrinfo). Python raises socket.gaierror with these numbers.
GAI_LINUX: Dict[str, int] = {
    "EAI_BADFLAGS": -1, "EAI_NONAME": -2, "EAI_AGAIN": -3, "EAI_FAIL": -4, "EAI_NODATA": -5,
    "EAI_FAMILY": -6, "EAI_SOCKTYPE": -7, "EAI_SERVICE": -8, "EAI_ADDRFAMILY": -9, "EAI_MEMORY": -10,
    "EAI_SYSTEM": -11, "EAI_OVERFLOW": -12,
}
GAI_MACOS: Dict[str, int] = {
    "EAI_ADDRFAMILY": 1, "EAI_AGAIN": 2, "EAI_BADFLAGS": 3, "EAI_FAIL": 4, "EAI_FAMILY": 5,
    "EAI_MEMORY": 6, "EAI_NODATA": 7, "EAI_NONAME": 8, "EAI_SERVICE": 9, "EAI_SOCKTYPE": 10,
    "EAI_SYSTEM": 11, "EAI_OVERFLOW": 14,
}
GAI_WINDOWS: Dict[str, int] = {"EAI_NONAME": 11001, "EAI_AGAIN": 11002, "EAI_FAIL": 11003}
GAI_NODE: Dict[str, int] = {
    "EAI_ADDRFAMILY": -3000, "EAI_AGAIN": -3001, "EAI_BADFLAGS": -3002, "EAI_CANCELED": -3003,
    "EAI_FAIL": -3004, "EAI_FAMILY": -3005, "EAI_MEMORY": -3006, "EAI_NODATA": -3007,
    "EAI_NONAME": -3008, "EAI_OVERFLOW": -3009, "EAI_SERVICE": -3010, "EAI_SOCKTYPE": -3011,
}
# glibc's gai_strerror texts.
GAI_TEXT: Dict[str, str] = {
    "EAI_BADFLAGS": "Bad value for ai_flags", "EAI_NONAME": "Name or service not known",
    "EAI_AGAIN": "Temporary failure in name resolution",
    "EAI_FAIL": "Non-recoverable failure in name resolution",
    "EAI_NODATA": "No address associated with hostname", "EAI_FAMILY": "ai_family not supported",
    "EAI_SOCKTYPE": "ai_socktype not supported", "EAI_SERVICE": "Servname not supported for ai_socktype",
    "EAI_ADDRFAMILY": "Address family for hostname not supported", "EAI_MEMORY": "Memory allocation failure",
    "EAI_SYSTEM": "System error", "EAI_OVERFLOW": "Result too large for supplied buffer",
    "EAI_CANCELED": "Request canceled",
}
GAI_MEANING: Dict[str, str] = {
    "EAI_NONAME": "the host name does not exist, or is misspelled: DNS answered that there is no such name",
    "EAI_AGAIN": "DNS could not be asked or did not answer in time; the name itself may be fine",
    "EAI_FAIL": "the DNS server failed for good on this name",
    "EAI_NODATA": "the name exists but has no address of the kind asked for (an IPv6-only name, for example)",
    "EAI_SERVICE": "the port or service name is not known (a misspelled service name, or a port given as text)",
    "EAI_SYSTEM": "a system error; errno says which",
}
GAI_CAUSES: Dict[str, List[str]] = {
    "EAI_NONAME": ["a typo in the host name, or a scheme or path left in it (\"https://example.com\" "
                   "instead of \"example.com\")",
                   "a name that only resolves on another network: a VPN, a company DNS or a Docker network",
                   "inside a container: a service name from docker compose used outside that network"],
    "EAI_AGAIN": ["no network, or the DNS server is unreachable",
                  "/etc/resolv.conf in a container or VM points at a resolver that is not there",
                  "a DNS server that was slow to answer; trying again may work"],
}

# Windows system errors (GetLastError, WinError N): name, English FormatMessage text, Python's errno name.
WINERROR: Dict[int, Tuple[str, str, str]] = {
    2: ("ERROR_FILE_NOT_FOUND", "The system cannot find the file specified.", "ENOENT"),
    3: ("ERROR_PATH_NOT_FOUND", "The system cannot find the path specified.", "ENOENT"),
    5: ("ERROR_ACCESS_DENIED", "Access is denied.", "EACCES"),
    6: ("ERROR_INVALID_HANDLE", "The handle is invalid.", "EBADF"),
    8: ("ERROR_NOT_ENOUGH_MEMORY", "Not enough memory resources are available to process this command.", "ENOMEM"),
    13: ("ERROR_INVALID_DATA", "The data is invalid.", "EINVAL"),
    15: ("ERROR_INVALID_DRIVE", "The system cannot find the drive specified.", "ENOENT"),
    17: ("ERROR_NOT_SAME_DEVICE", "The system cannot move the file to a different disk drive.", "EXDEV"),
    19: ("ERROR_WRITE_PROTECT", "The media is write protected.", "EACCES"),
    21: ("ERROR_NOT_READY", "The device is not ready.", "EACCES"),
    32: ("ERROR_SHARING_VIOLATION",
         "The process cannot access the file because it is being used by another process.", "EACCES"),
    33: ("ERROR_LOCK_VIOLATION",
         "The process cannot access the file because another process has locked a portion of the file.", "EACCES"),
    53: ("ERROR_BAD_NETPATH", "The network path was not found.", "ENOENT"),
    67: ("ERROR_BAD_NET_NAME", "The network name cannot be found.", "ENOENT"),
    80: ("ERROR_FILE_EXISTS", "The file exists.", "EEXIST"),
    87: ("ERROR_INVALID_PARAMETER", "The parameter is incorrect.", "EINVAL"),
    109: ("ERROR_BROKEN_PIPE", "The pipe has been ended.", "EPIPE"),
    111: ("ERROR_BUFFER_OVERFLOW", "The file name is too long.", "EINVAL"),
    112: ("ERROR_DISK_FULL", "There is not enough space on the disk.", "ENOSPC"),
    121: ("ERROR_SEM_TIMEOUT", "The semaphore timeout period has expired.", "EINVAL"),
    123: ("ERROR_INVALID_NAME", "The filename, directory name, or volume label syntax is incorrect.", "EINVAL"),
    126: ("ERROR_MOD_NOT_FOUND", "The specified module could not be found.", "EINVAL"),
    127: ("ERROR_PROC_NOT_FOUND", "The specified procedure could not be found.", "EINVAL"),
    145: ("ERROR_DIR_NOT_EMPTY", "The directory is not empty.", "ENOTEMPTY"),
    183: ("ERROR_ALREADY_EXISTS", "Cannot create a file when that file already exists.", "EEXIST"),
    193: ("ERROR_BAD_EXE_FORMAT", "%1 is not a valid Win32 application.", "ENOEXEC"),
    206: ("ERROR_FILENAME_EXCED_RANGE", "The filename or extension is too long.", "ENOENT"),
    225: ("ERROR_VIRUS_INFECTED",
          "Operation did not complete successfully because the file contains a virus or potentially "
          "unwanted software.", "EINVAL"),
    231: ("ERROR_PIPE_BUSY", "All pipe instances are busy.", "EINVAL"),
    232: ("ERROR_NO_DATA", "The pipe is being closed.", "EPIPE"),
    233: ("ERROR_PIPE_NOT_CONNECTED", "No process is on the other end of the pipe.", "EINVAL"),
    267: ("ERROR_DIRECTORY", "The directory name is invalid.", "ENOTDIR"),
    740: ("ERROR_ELEVATION_REQUIRED", "The requested operation requires elevation.", "EINVAL"),
    995: ("ERROR_OPERATION_ABORTED",
          "The I/O operation has been aborted because of either a thread exit or an application request.", "EINVAL"),
    1223: ("ERROR_CANCELLED", "The operation was canceled by the user.", "EINVAL"),
    1314: ("ERROR_PRIVILEGE_NOT_HELD", "A required privilege is not held by the client.", "EINVAL"),
    1455: ("ERROR_COMMITMENT_LIMIT", "The paging file is too small for this operation to complete.", "EINVAL"),
    10013: ("WSAEACCES", "An attempt was made to access a socket in a way forbidden by its access permissions.",
            "EACCES"),
    10035: ("WSAEWOULDBLOCK", "A non-blocking socket operation could not be completed immediately.", "EWOULDBLOCK"),
    10048: ("WSAEADDRINUSE",
            "Only one usage of each socket address (protocol/network address/port) is normally permitted.",
            "EADDRINUSE"),
    10049: ("WSAEADDRNOTAVAIL", "The requested address is not valid in its context.", "EADDRNOTAVAIL"),
    10050: ("WSAENETDOWN", "A socket operation encountered a dead network.", "ENETDOWN"),
    10051: ("WSAENETUNREACH", "A socket operation was attempted to an unreachable network.", "ENETUNREACH"),
    10053: ("WSAECONNABORTED", "An established connection was aborted by the software in your host machine.",
            "ECONNABORTED"),
    10054: ("WSAECONNRESET", "An existing connection was forcibly closed by the remote host.", "ECONNRESET"),
    10057: ("WSAENOTCONN",
            "A request to send or receive data was disallowed because the socket is not connected and (when "
            "sending on a datagram socket using a sendto call) no address was supplied.", "ENOTCONN"),
    10060: ("WSAETIMEDOUT",
            "A connection attempt failed because the connected party did not properly respond after a period "
            "of time, or established connection failed because connected host has failed to respond.",
            "ETIMEDOUT"),
    10061: ("WSAECONNREFUSED", "No connection could be made because the target machine actively refused it.",
            "ECONNREFUSED"),
    10064: ("WSAEHOSTDOWN", "A socket operation failed because the destination host was down.", "EHOSTDOWN"),
    10065: ("WSAEHOSTUNREACH", "A socket operation was attempted to an unreachable host.", "EHOSTUNREACH"),
    11001: ("WSAHOST_NOT_FOUND", "No such host is known.", ""),
    11002: ("WSATRY_AGAIN",
            "This is usually a temporary error during hostname resolution and means that the local server "
            "did not receive a response from an authoritative server.", ""),
    11004: ("WSANO_DATA", "The requested name is valid, but no data of the requested type was found.", ""),
}
# The OSError subclass Python raises for a Windows error, where it is not plain OSError.
WINERROR_PYTHON: Dict[int, str] = {
    2: "FileNotFoundError", 3: "FileNotFoundError", 5: "PermissionError", 15: "FileNotFoundError",
    19: "PermissionError", 21: "PermissionError", 32: "PermissionError", 33: "PermissionError",
    53: "FileNotFoundError", 67: "FileNotFoundError", 80: "FileExistsError", 109: "BrokenPipeError",
    183: "FileExistsError", 206: "FileNotFoundError", 232: "BrokenPipeError", 267: "NotADirectoryError",
    10013: "PermissionError", 10035: "BlockingIOError", 10053: "ConnectionAbortedError",
    10054: "ConnectionResetError", 10060: "TimeoutError", 10061: "ConnectionRefusedError",
}
WINERROR_CAUSES: Dict[int, List[str]] = {
    2: ["a typo in the file name, or a relative path read from another working directory",
        "when starting a program: the program itself is not on PATH (subprocess without shell=True "
        "cannot run a .cmd or .bat by its bare name either)"],
    3: ["a folder in the path does not exist", "a path written with a drive or share that is not there"],
    5: ["the file or folder is read-only, or belongs to another user or to the system",
        "the path is a folder where a file was expected",
        "antivirus or another program holds the file while it is being replaced or deleted",
        "writing under C:\\Program Files or C:\\Windows without an elevated (administrator) process"],
    32: ["another program has the file open: an editor, a second copy of the program, antivirus, the search "
         "indexer, OneDrive or Dropbox syncing it",
         "the program itself still has the file open while deleting or renaming it (close it first)"],
    123: ["a character Windows does not allow in names: < > : \" | ? *",
          "a path pasted with quotes around it, or a URL or Linux path used as a Windows path"],
    126: ["a DLL the module needs is missing (often the Visual C++ Redistributable), or a 32/64-bit mismatch",
          "for a Python extension: a DLL the package needs is not on the DLL search path"],
    193: ["a 32-bit or 64-bit mismatch, a file for another system (a Linux binary or a script) run as a program",
          "a damaged or half-downloaded .exe"],
    206: ["a path longer than 260 characters; enable long paths or use a shorter folder"],
    740: ["the program asks to run as administrator; start it from an elevated window"],
    1314: ["creating a symbolic link without Developer Mode or administrator rights"],
    10048: ["another program, or an earlier copy of this one, is still listening on the port",
            "netstat -ano | findstr :<port> shows which process holds it"],
    10053: ["the local side (often a firewall or antivirus) closed the connection"],
    10054: ["the server closed the connection: it crashed, restarted or rejected what was sent",
            "a proxy, load balancer or firewall cut an idle connection"],
    10060: ["the host did not answer at all: a firewall dropping packets, a wrong address, or the host is down"],
    10061: ["nothing is listening on that port: the server is not running, listens on another port, or only "
             "on another address (127.0.0.1 versus the machine's IP)"],
    11001: ["the host name does not exist or is misspelled, or DNS cannot be reached"],
}

# Plain words and common causes for the errors people meet most.
MEANING: Dict[str, str] = {
    "EPERM": "the operation is not allowed for this process at all, whatever the file's permissions "
             "(compare EACCES, which is about permissions)",
    "ENOENT": "a file or directory in the path does not exist",
    "ESRCH": "no process with that id exists (it has already exited)",
    "EINTR": "a signal arrived while the call was waiting; the call can simply be tried again",
    "EIO": "a low-level read or write failed: the disk, the device, or a network file system",
    "E2BIG": "the arguments and environment passed to a new program are too large",
    "ENOEXEC": "the file is not something the system can run",
    "EBADF": "the file descriptor is not open, or not open for this (reading from a write-only file)",
    "ECHILD": "there is no child process to wait for",
    "EAGAIN": "the operation would have to wait, and the file or socket is non-blocking; try again later",
    "ENOMEM": "the system could not give the process the memory it asked for",
    "EACCES": "permissions do not allow it: the file's mode, its owner, or a directory on the path",
    "EBUSY": "the file, device or mount point is in use",
    "EEXIST": "something with that name already exists",
    "EXDEV": "a rename or hard link across two file systems, which cannot be done in one step",
    "ENOTDIR": "a part of the path that should be a directory is a file",
    "EISDIR": "a directory was given where a file was expected",
    "EINVAL": "an argument is not valid for this call",
    "ENFILE": "the whole system has run out of open files",
    "EMFILE": "this process has run out of open files (its limit, ulimit -n)",
    "ENOTTY": "a terminal operation on something that is not a terminal",
    "ETXTBSY": "the program file is being written while it runs, or run while it is being written",
    "ENOSPC": "the disk (or its inodes, or the inotify watch limit) is full",
    "EROFS": "the file system is mounted read-only",
    "EPIPE": "writing to a pipe or socket whose other end is closed",
    "ENAMETOOLONG": "a file name or path is longer than the system allows",
    "ENOSYS": "the system call or function is not available on this system or in this sandbox",
    "ENOTEMPTY": "a directory that still has entries cannot be removed or replaced",
    "ELOOP": "symbolic links point at each other in a loop, or too many follow one another",
    "EADDRINUSE": "another socket already uses that address and port",
    "EADDRNOTAVAIL": "the address does not belong to this machine (binding), or no local port is free (connecting)",
    "ENETUNREACH": "no route to that network: no connection, or the address family is not configured (IPv6)",
    "ECONNABORTED": "the connection was ended on this machine's side",
    "ECONNRESET": "the other side closed the connection abruptly (a TCP reset)",
    "ENOTCONN": "the socket is not connected",
    "ETIMEDOUT": "the other side did not answer in time",
    "ECONNREFUSED": "the host answered, but nothing accepts connections on that port",
    "EHOSTUNREACH": "no route to the host: it is down, or a router or firewall says it cannot be reached",
    "EINPROGRESS": "a non-blocking connect has started and is not finished yet; not a failure by itself",
    "ESTALE": "a file on a network file system (NFS) changed or vanished on the server",
    "EDQUOT": "the user's disk quota is used up",
    "EOPNOTSUPP": "the operation is not supported for this kind of file or socket",
    "ENOTSUP": "the operation is not supported here",
    "EILSEQ": "bytes that are not valid in the expected character encoding",
    "EBADARCH": "the binary is built for another CPU (an Intel binary without Rosetta, or the reverse)",
}

CAUSES: Dict[str, List[str]] = {
    "ENOENT": ["a typo, or a relative path read from a different working directory than expected",
               "when starting a program: the program is not installed or not on PATH",
               "a script whose #! line names an interpreter that is not there (\"/usr/bin/env: 'python': "
               "No such file or directory\"), or that has Windows line endings (CRLF) after it",
               "a symbolic link whose target is gone"],
    "EACCES": ["the file lacks read, write or execute permission for this user (ls -l shows it)",
               "a directory on the path lacks execute (search) permission",
               "running a script without the execute bit (chmod +x) or from a file system mounted noexec",
               "binding a port below 1024 without privileges",
               "on macOS: privacy protection (Full Disk Access) for Desktop, Documents or Downloads"],
    "EPERM": ["changing the owner of a file, or killing another user's process, without privileges",
              "a file marked immutable (chattr +i) or a macOS System Integrity Protection path",
              "a container or sandbox (seccomp, missing capabilities) that forbids the call"],
    "EEXIST": ["creating a file or directory that is already there (mkdir without -p, os.makedirs without "
               "exist_ok=True, open with O_EXCL or mode \"x\")"],
    "EMFILE": ["a program that opens files or sockets in a loop and never closes them",
               "a low open-file limit (ulimit -n, often 256 on macOS); raise it or close handles"],
    "ENFILE": ["the system-wide limit (fs.file-max on Linux) is reached, usually by one leaking program"],
    "ENOSPC": ["the disk is full (df -h)", "inodes are used up by many small files (df -i)",
               "Linux: the inotify watch limit (fs.inotify.max_user_watches) reached by file watchers in "
               "editors or dev servers"],
    "EADDRINUSE": ["the server is already running, or an earlier copy has not exited",
                   "another program uses the port (lsof -i :<port> or ss -ltnp shows which)",
                   "a socket from a just-stopped server is still in TIME_WAIT (SO_REUSEADDR avoids it)"],
    "ECONNREFUSED": ["the server is not running, or has not finished starting",
                     "it listens on another port, or only on 127.0.0.1 while you connect to another address",
                     "inside a container, localhost is the container itself, not the host machine",
                     "a firewall that answers with a reset instead of dropping"],
    "ECONNRESET": ["the server crashed, restarted or closed the connection while answering",
                   "a proxy, load balancer or NAT dropped an idle keep-alive connection",
                   "speaking plain HTTP to a TLS port (or the reverse)"],
    "ETIMEDOUT": ["a firewall silently dropping packets, so nothing ever answers",
                  "a wrong address or a host that is down", "a very slow or overloaded server"],
    "EHOSTUNREACH": ["the host is down or on a network this machine has no route to (VPN not connected)",
                     "a firewall that answers with \"host unreachable\""],
    "ENETUNREACH": ["no network connection", "an IPv6 address tried on a network without IPv6"],
    "EPIPE": ["the reading side exited first, as in `cmd | head`; usually harmless",
              "the peer closed a socket the program was still writing to"],
    "ENOTDIR": ["a file is in the path where a directory was expected (\"config/x\" when config is a file)"],
    "EISDIR": ["opening a directory as a file, often an empty or missing file name joined to a directory"],
    "ENOTEMPTY": ["removing a directory that still has files (use a recursive remove), or renaming onto one"],
    "EXDEV": ["os.rename or mv across file systems, as from /tmp to a mounted volume; shutil.move copies instead"],
    "EROFS": ["a file system mounted read-only, often after errors, or a container's read-only root"],
    "EBUSY": ["unmounting a file system that a process still uses (lsof shows which)",
              "removing a mount point, or a file Windows-style locked by another program over a share"],
    "ETXTBSY": ["writing over a program file that is running (copy to a new name and rename instead)"],
    "ENOEXEC": ["a binary for another system or CPU", "a script without a #! line run directly"],
    "EINVAL": ["a flag, size or value the call does not accept", "an unsupported option on this file system"],
    "ENOMEM": ["memory or address space ran out, or a container memory limit",
               "a fork of a very large process under strict overcommit settings"],
    "E2BIG": ["a command line with thousands of file names (a glob over a huge directory); use xargs or find -exec"],
    "EAGAIN": ["a non-blocking socket or pipe with nothing to read yet, or a full buffer to write",
               "fork failed because the process limit (ulimit -u, a container pids limit) was reached"],
    "EINTR": ["Ctrl+C or another signal arrived during a blocking call; Python retries most calls itself (PEP 475)"],
    "ELOOP": ["a symbolic link that points at itself or at a link back to it"],
    "ENAMETOOLONG": ["a generated file name (a cache key, a URL) longer than 255 bytes"],
    "ESTALE": ["the file was deleted or replaced on the NFS server; reopening it, or remounting, helps"],
    "EBADF": ["using a file or socket after it was closed", "closing the same descriptor twice"],
    "ENOSYS": ["a sandbox, an old kernel or an emulator that lacks the call"],
    "EOPNOTSUPP": ["a file system that lacks the feature (locks, extended attributes, reflinks)"],
    "ENOTSUP": ["a file system that lacks the feature (locks, extended attributes, reflinks)"],
    "EBADARCH": ["an x86_64 binary on Apple silicon without Rosetta 2 installed"],
    "EILSEQ": ["a file name or text in another encoding than the locale expects"],
}

_SPLIT = re.compile(r"[\s,;]+")
_WINERROR = re.compile(r"\[?\s*win(?:dows)?[\s_-]*error\]?\s*[:#=]?\s*(-?\d+)\]?", re.IGNORECASE)
_NUMBER = re.compile(r"^[+-]?\d+$")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{1,40}$")
_LOOKUP_HINT = re.compile(r"gaierror|getaddrinfo|name resolution|nodename|servname|name or service|"
                          r"no address associated|no such host", re.IGNORECASE)
_FILLER = {"errno", "error", "err", "os", "code", "no", "number", "and", "or", "with", "=", ":"}
EXCEPTIONS = sorted(set(PYTHON.values()))


def all_names() -> List[str]:
    return sorted(set(LINUX) | set(MACOS) | set(WINDOWS))


def _row(label: str, text: str) -> str:
    return f"  {label:<9} {text}".rstrip()


def _bullets(title: str, items: List[str]) -> List[str]:
    return [title] + [f"  - {item}" for item in items] if items else []


def _numbers_line(name: str) -> str:
    """``111 on Linux, 61 on macOS, 10061 in Python on Windows (WinError 10061, WSAECONNREFUSED)``."""
    canonical = ALIASES.get(name, name)
    linux, mac = LINUX.get(canonical), MACOS.get(canonical)
    win = WINDOWS_ALIASES.get(name, WINDOWS.get(canonical))
    if linux is not None and linux == mac == win:
        return f"{linux} on Linux, macOS and Windows"
    parts = []
    if linux is not None and linux == mac:
        parts.append(f"{linux} on Linux and macOS")
    else:
        if linux is not None:
            parts.append(f"{linux} on Linux")
        if mac is not None:
            parts.append(f"{mac} on macOS")
    if win is not None:
        wsa = f" (WinError {win}, WSA{name})" if win >= 10000 else ""
        parts.append(f"{win} in Python on Windows{wsa}")
    return ", ".join(parts)


def _node_line(name: str) -> Optional[str]:
    win = NODE_WINDOWS.get(name)
    if win is None:
        return None
    unix = []
    linux, mac = LINUX.get(name), MACOS.get(name)
    if linux is not None and linux == mac:
        unix.append(f"-{linux} on Linux and macOS")
    else:
        if linux is not None:
            unix.append(f"-{linux} on Linux")
        if mac is not None:
            unix.append(f"-{mac} on macOS")
    return f"code \"{name}\"; errno " + ", ".join(unix + [f"{win} on Windows"])


def describe_name(name: str) -> List[str]:
    """The block for one errno name."""
    canonical = ALIASES.get(name, name)
    title = f"{name}: {TEXT[canonical]}"
    lines = [title]
    if canonical != name:
        lines.append(_row("same as", f"{canonical}: the two names share one number on Linux and macOS"))
    lines.append(_row("number", _numbers_line(name)))
    exc = PYTHON.get(canonical)
    lines.append(_row("Python", exc if exc else "OSError (no more specific subclass)"))
    node = _node_line(canonical)
    if node:
        lines.append(_row("Node.js", node))
    if canonical in MEANING:
        lines.append(_row("meaning", MEANING[canonical]))
    lines += _bullets("Common causes", CAUSES.get(canonical, []))
    notes = []
    if canonical not in LINUX:
        notes.append(f"{canonical} exists only on macOS")
    elif canonical not in MACOS:
        notes.append(f"macOS has no {canonical}")
    if canonical == "EACCES":
        notes.append("EPERM is the other \"not allowed\": it means no permission setting would allow it")
    lines += _bullets("Notes", notes)
    return lines


def describe_gai(name: str) -> List[str]:
    parts = [f"{GAI_LINUX[name]} on Linux"] if name in GAI_LINUX else []
    if name in GAI_MACOS:
        parts.append(f"{GAI_MACOS[name]} on macOS")
    if name in GAI_WINDOWS:
        parts.append(f"{GAI_WINDOWS[name]} on Windows")
    lines = [f"{name}: {GAI_TEXT[name]} (a host name lookup error, from getaddrinfo)"]
    if parts:
        lines.append(_row("number", ", ".join(parts) + " (Python raises socket.gaierror with it)"))
    if name in GAI_NODE:
        code = "ENOTFOUND" if name in ("EAI_NONAME", "EAI_NODATA") else name
        lines.append(_row("Node.js", f"code \"{code}\" (\"getaddrinfo {code} <host>\"); errno {GAI_NODE[name]}"))
    if name in GAI_MEANING:
        lines.append(_row("meaning", GAI_MEANING[name]))
    lines += _bullets("Common causes", GAI_CAUSES.get(name, []))
    if name == "EAI_NONAME":
        lines += _bullets("Notes", ["macOS says \"nodename nor servname provided, or not known\" and Windows "
                                    "\"getaddrinfo failed\" for the same thing"])
    return lines


def describe_winerror(code: int) -> List[str]:
    if code not in WINERROR:
        lines = [f"WinError {code}", _row("meaning", "a Windows system error this plugin does not list")]
        return lines + _bullets("Notes", [f"`certutil -error {code}` or `net helpmsg {code}` on Windows prints "
                                          "its name and text"])
    name, text, errno_name = WINERROR[code]
    lines = [f"WinError {code}: {name}", _row("text", text)]
    exc = WINERROR_PYTHON.get(code, "OSError")
    if errno_name:
        number = WINDOWS_ALIASES.get(errno_name, WINDOWS.get(errno_name))
        lines.append(_row("Python", f"{exc}, with errno {number} ({errno_name}) and winerror {code}"))
    else:
        lines.append(_row("Python", f"socket.gaierror [Errno {code}] getaddrinfo failed" if code == 11001
                          else f"socket.gaierror [Errno {code}]"))
    lines += _bullets("Common causes", WINERROR_CAUSES.get(code, []))
    return lines


def _number_meanings(n: int) -> Tuple[List[str], List[Tuple[str, object]]]:
    """Rows saying what each system calls the number, and the blocks to explain (kind, key)."""
    rows: List[str] = []
    blocks: List[Tuple[str, object]] = []

    def add(kind: str, key: object) -> None:
        if (kind, key) not in blocks:
            blocks.append((kind, key))

    if n > 0:
        linux = next((k for k, v in LINUX.items() if v == n), None)
        mac = next((k for k, v in MACOS.items() if v == n), None)
        win = next((k for k, v in WINDOWS.items() if v == n), None)
        if n == 10035:
            win = "EWOULDBLOCK"
        rows.append(_row("Linux", f"{linux}: {TEXT[linux]}" if linux else "no errno with this number"))
        rows.append(_row("macOS", f"{mac}: {TEXT[mac]}" if mac else "no errno with this number"))
        if win:
            rows.append(_row("Windows", f"{win} in Python's errno" + (" (a Winsock number)" if n >= 10000 else "")))
        elif n in WINERROR:
            rows.append(_row("Windows", f"not an errno; as WinError {n} it is {WINERROR[n][0]}"))
        else:
            rows.append(_row("Windows", "no errno with this number in Python"))
        for name in (linux, mac, win):
            if name:
                add("name", name)
        gai_mac = next((k for k, v in GAI_MACOS.items() if v == n), None)
        if gai_mac:
            rows.append(_row("lookup", f"from socket.gaierror on macOS it is {gai_mac} instead (a host name lookup)"))
            add("gai", gai_mac)
        gai_win = next((k for k, v in GAI_WINDOWS.items() if v == n), None)
        if gai_win:
            rows.append(_row("lookup", f"from socket.gaierror on Windows it is {gai_win} (a host name lookup)"))
            add("gai", gai_win)
        if n in WINERROR and not win:
            add("winerror", n)
        elif n in WINERROR:
            rows.append(_row("WinError", f"as a Windows system error, {n} is {WINERROR[n][0]}"))
    else:
        node_win = next((k for k, v in NODE_WINDOWS.items() if v == n), None)
        node_gai = next((k for k, v in GAI_NODE.items() if v == n), None)
        gai = next((k for k, v in GAI_LINUX.items() if v == n), None)
        if node_win:
            rows.append(_row("Node.js", f"{node_win} on Windows (libuv's number)"))
            add("name", node_win)
        elif n in NODE_ONLY:
            code, words = NODE_ONLY[n]
            rows.append(_row("Node.js", f"{code}: {words}"))
        elif node_gai:
            code = "ENOTFOUND" if node_gai in ("EAI_NONAME", "EAI_NODATA") else node_gai
            rows.append(_row("Node.js", f"{node_gai}, reported as code \"{code}\" (a host name lookup, any system)"))
            add("gai", node_gai)
        else:
            if gai:
                rows.append(_row("lookup", f"{gai} from socket.gaierror on Linux: {GAI_TEXT[gai]}"))
                add("gai", gai)
            linux = next((k for k, v in LINUX.items() if v == -n), None)
            mac = next((k for k, v in MACOS.items() if v == -n), None)
            if linux or mac:
                same = linux if linux == mac else None
                if same:
                    text = f"{same} on Linux and macOS"
                else:
                    text = " or ".join(x for x in (f"{linux} on Linux" if linux else "",
                                                   f"{mac} on macOS" if mac else "") if x)
                rows.append(_row("negated", f"minus an errno, as Node.js and the Linux kernel report it: {text}"))
                for name in (linux, mac):
                    if name:
                        add("name", name)
            if not rows:
                rows.append(_row("meaning", "no errno, lookup error or Node.js code has this number"))
    return rows, blocks


def describe_number(n: int, written: str, lookup_first: bool = False) -> List[str]:
    if abs(n) > 99999:
        raise ValueError(f"{written} is too large to be an errno; Windows HRESULTs and NTSTATUS codes are "
                         "not covered (the exit-ref plugin explains exit statuses like 0xC0000005)")
    rows, blocks = _number_meanings(n)
    if lookup_first:  # the pasted text speaks of a host name lookup
        blocks.sort(key=lambda block: block[0] != "gai")
    out = ["\n".join([f"Errno {n}"] + rows)]
    for kind, key in blocks:
        out.append("\n".join(_block(kind, key)))
    return ["\n\n".join(out)]


def _block(kind: str, key: object) -> List[str]:
    if kind == "name":
        return describe_name(str(key))
    if kind == "gai":
        return describe_gai(str(key))
    return describe_winerror(int(key))  # type: ignore[arg-type]


def describe_exception(exc: str) -> List[str]:
    names = [name for name, cls in PYTHON.items() if cls == exc]
    lines = [f"{exc}: a Python OSError subclass", _row("errno", ", ".join(names))]
    windows = sorted(code for code, cls in WINERROR_PYTHON.items() if cls == exc)
    if windows:
        lines.append(_row("Windows", "also raised for " + ", ".join(f"WinError {c}" for c in windows)))
    out = ["\n".join(lines)]
    for name in names:
        out.append("\n".join(describe_name(name)))
    return ["\n\n".join(out)]


def _canonical_name(text: str) -> Optional[Tuple[str, object]]:
    upper = text.upper()
    if upper.startswith("UV_"):
        upper = upper[3:]
    if upper == "ENOTFOUND":
        return "gai", "EAI_NONAME"
    if upper in GAI_TEXT:
        return "gai", upper
    if upper in TEXT or upper in ALIASES:
        return "name", upper
    if upper.startswith("WSAE") and upper[3:] in WINDOWS:
        return "winerror", WINDOWS[upper[3:]]
    for code, (name, _, _) in WINERROR.items():
        if name == upper:
            return "winerror", code
    for exc in EXCEPTIONS:
        if exc.upper() == upper:
            return "exception", exc
    return None


def read_value(token: str) -> Tuple[str, object]:
    """(kind, value): ("number", int), ("name", str), ("gai", str), ("winerror", int) or ("exception", str)."""
    text = token.strip().strip("[]()")
    if text.lower().startswith("winerror:"):
        return "winerror", int(text.split(":", 1)[1])
    if _NUMBER.match(text):
        return "number", int(text, 10)
    if text.lower().startswith("0x"):
        raise ValueError(f"{token!r} is hex; errno values are decimal (for a Windows exit status such as "
                         "0xC0000005, the exit-ref plugin explains it)")
    if _NAME.match(text):
        found = _canonical_name(text)
        if found:
            return found
    raise ValueError(f"{token!r} is not an errno: try ECONNREFUSED, 111, -4058, WinError 32 or "
                     "FileNotFoundError")


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1].strip()
    return text


def _tokens(text: str) -> List[str]:
    text = _WINERROR.sub(lambda m: f" winerror:{m.group(1)} ", text)
    tokens = []
    for token in _SPLIT.split(text):
        bare = token.strip("[]():")
        if bare and bare.lower() not in _FILLER:
            tokens.append(bare)
    return tokens


def _looks_like_value(token: str) -> bool:
    """A token that should be an error value: a number, an E... or WSA... name, an ...Error class."""
    return bool(_NUMBER.match(token) or token.lower().startswith(("winerror:", "0x"))
                or re.match(r"^(E[A-Z0-9_]+|WSA[A-Z_]+|UV_[A-Z0-9_]+|ERROR_[A-Z_]+|[A-Za-z]+Error)$", token))


def values(text: str) -> List[Tuple[str, object]]:
    """The error values in the text. Other words are skipped, so a whole error line can be pasted."""
    found = []
    for token in _tokens(text):
        try:
            found.append(read_value(token))
        except ValueError:
            if _looks_like_value(token):
                raise
    return found


def expand(target: str) -> str:
    """What ``@errno:<target>`` puts into the message."""
    text = _unquote(target)
    hint = "try @errno:ECONNREFUSED, @errno:111 or @errno:WinError:32"
    if not text:
        raise ValueError(f"no error given; {hint}")
    if len(text) > MAX_TARGET_CHARS:
        raise ValueError(f"the value is {len(text)} characters; up to {MAX_TARGET_CHARS} are read")
    found = values(text)
    if not found:
        raise ValueError(f"{text!r} holds no errno, error name or Windows error; {hint}")
    if len(found) > MAX_VALUES:
        raise ValueError(f"{len(found)} values given; up to {MAX_VALUES} are explained at once")
    blocks = []
    for kind, value in found:
        if kind == "number":
            blocks.extend(describe_number(int(value), str(value),  # type: ignore[arg-type]
                                          lookup_first=bool(_LOOKUP_HINT.search(text))))
        elif kind == "exception":
            blocks.extend(describe_exception(str(value)))
        else:
            blocks.append("\n".join(_block(kind, value)))
    return "\n\n".join(blocks)


def _short_numbers(name: str) -> str:
    """``111 Linux, 61 macOS, 10061 Windows``."""
    canonical = ALIASES.get(name, name)
    pairs = [(LINUX.get(canonical), "Linux"), (MACOS.get(canonical), "macOS"),
             (WINDOWS_ALIASES.get(name, WINDOWS.get(canonical)), "Windows")]
    return _grouped([(str(n), system) for n, system in pairs if n is not None], " ")


def _grouped(pairs: List[Tuple[str, str]], joiner: str) -> str:
    """Join (value, system) pairs, naming each value once: ``ENOENT on Linux, macOS and Windows``."""
    order: List[str] = []
    systems: Dict[str, List[str]] = {}
    for value, system in pairs:
        if value not in systems:
            order.append(value)
            systems[value] = []
        systems[value].append(system)
    out = []
    for value in order:
        names = systems[value]
        where = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        out.append(f"{value}{joiner}{where}")
    return ", ".join(out)


def summary(token: str) -> str:
    """A one-line preview: ``ECONNREFUSED = Connection refused (111 Linux, 61 macOS, 10061 Windows)``."""
    kind, value = read_value(token)
    if kind == "name":
        name = ALIASES.get(str(value), str(value))
        return f"{value} = {TEXT[name]} ({_short_numbers(str(value))})"
    if kind == "gai":
        return f"{value} = {GAI_TEXT[str(value)]} (host name lookup)"
    if kind == "winerror":
        code = int(value)  # type: ignore[arg-type]
        return f"WinError {code} = {WINERROR[code][0] if code in WINERROR else 'not listed'}"
    if kind == "exception":
        return f"{value} = errno " + ", ".join(n for n, c in PYTHON.items() if c == value)
    n = int(value)  # type: ignore[arg-type]
    if abs(n) > 99999:
        raise ValueError("too large")
    if n > 0:
        pairs = [(next((k for k, v in LINUX.items() if v == n), None), "Linux"),
                 (next((k for k, v in MACOS.items() if v == n), None), "macOS"),
                 ("EWOULDBLOCK" if n == 10035 else next((k for k, v in WINDOWS.items() if v == n), None),
                  "Windows")]
        parts = [_grouped([(k, system) for k, system in pairs if k], " on ")] if any(k for k, _ in pairs) else []
        for table, system in ((GAI_MACOS, "macOS"), (GAI_WINDOWS, "Windows")):
            gai = next((k for k, v in table.items() if v == n), None)
            if gai:
                parts.append(f"{gai} in a {system} host name lookup")
        if not parts and n in WINERROR:
            parts.append(f"WinError {n} {WINERROR[n][0]}")
    else:
        node_win = next((k for k, v in NODE_WINDOWS.items() if v == n), None)
        node_gai = next((k for k, v in GAI_NODE.items() if v == n), None)
        gai = next((k for k, v in GAI_LINUX.items() if v == n), None)
        linux = next((k for k, v in LINUX.items() if v == -n), None)
        mac = next((k for k, v in MACOS.items() if v == -n), None)
        parts = []
        if node_win:
            parts.append(f"{node_win} in Node.js on Windows")
        elif n in NODE_ONLY:
            parts.append(f"{NODE_ONLY[n][0]} in Node.js")
        elif node_gai:
            parts.append(f"{node_gai} in Node.js (code ENOTFOUND)" if node_gai in ("EAI_NONAME", "EAI_NODATA")
                         else f"{node_gai} in Node.js")
        else:
            if gai:
                parts.append(f"{gai} in a Linux host name lookup")
            unix = [(f"-{k}", system) for k, system in ((linux, "Linux"), (mac, "macOS")) if k]
            if unix:
                parts.append(_grouped(unix, " in Node.js on "))
    return f"{n} = " + "; ".join(parts) if parts else f"{n} = not a known errno"


def preview(query: str) -> List[Tuple[str, str, str]]:
    """Suggestions for the TUI and desktop app: (inserted text, display, meta)."""
    text = _unquote(query)
    if not text:
        return [(_insert(_tokens(example)[0]), summary(_tokens(example)[0]), "example") for example in EXAMPLES]
    tokens = _tokens(text)
    if len(tokens) != 1:
        return []
    try:
        shown = summary(tokens[0])
    except ValueError:
        return []
    return [(_insert(tokens[0]), shown, "errno")]


def _insert(token: str) -> str:
    """The value to insert after ``@errno:``, one word Hermes reads whole: ``WinError:32``."""
    return "WinError:" + token.split(":", 1)[1] if token.lower().startswith("winerror:") else token
