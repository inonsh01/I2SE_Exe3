"""The firmware's server loop (D12, D13, D23, 008 research R1).

Platform-neutral: it runs on the ESP32, on the MicroPython Unix port and on CPython. The work per
connection is the shared StreamSession, the same one the PC algo-server uses (D14). Board-only
parts (WiFi, LED) are in board.py.
"""
import gc
import socket
import sys

from elevator_core.protocol import StreamSession

import settings

RECV_BYTES = 1024


def free_memory():
    """Free heap in bytes where the platform says (MicroPython), else None (CPython)."""
    mem_free = getattr(gc, "mem_free", None)
    return mem_free() if mem_free is not None else None


def runtime_text():
    """E.g. 'micropython 1.29.0 on esp32': goes in the start-up log, so a report says what ran."""
    version = ".".join([str(n) for n in sys.implementation.version[:3]])
    return "%s %s on %s" % (sys.implementation.name, version, sys.platform)


def peer_text(addr):
    """'ip:port' for an accepted address: a tuple (ESP32, CPython) or raw sockaddr bytes (Unix port)."""
    if isinstance(addr, tuple) and len(addr) >= 2:
        return "%s:%d" % (addr[0], addr[1])
    if isinstance(addr, (bytes, bytearray)) and len(addr) >= 8:
        return "%d.%d.%d.%d:%d" % (addr[4], addr[5], addr[6], addr[7], addr[2] * 256 + addr[3])
    return "?"


def open_listener(port, host="0.0.0.0"):
    """A listening TCP socket. Raises OSError if the address is unavailable."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(socket.getaddrinfo(host, port)[0][-1])
    listener.listen(1)
    return listener


def _no_delay(conn):
    """Send small replies at once where the platform allows (MicroPython has no IPPROTO_TCP)."""
    level = getattr(socket, "IPPROTO_TCP", None)
    option = getattr(socket, "TCP_NODELAY", None)
    if level is not None and option is not None:
        try:
            conn.setsockopt(level, option, 1)
        except OSError:
            pass


def send_all(conn, data):
    """Send every byte. Older MicroPython sockets (before 1.27) have no sendall, and send may
    take only part of the data."""
    sendall = getattr(conn, "sendall", None)
    if sendall is not None:
        sendall(data)
        return
    view = memoryview(data)
    while len(view):
        sent = conn.send(view)
        if sent is None:  # non-blocking socket with a full buffer; ours are blocking
            sent = 0
        view = view[sent:]


def serve_connection(conn, allocator, log, mem_free=free_memory, gc_every=settings.GC_EVERY,
                     mem_every=settings.MEM_EVERY):
    """Serve one simulator until it closes the connection or the link fails.

    Returns (requests, answered): request lines seen and responses sent. Bad lines are skipped and logged (FR-005). Memory is collected
    every `gc_every` requests and reported every `mem_every` requests (FR-007).
    """
    stream = StreamSession(allocator, on_error=lambda message: log("protocol error: " + message))
    next_gc, next_report = gc_every, mem_every
    sent = 0  # responses actually sent; a failed send does not count
    _no_delay(conn)
    try:
        while True:
            try:
                chunk = conn.recv(RECV_BYTES)
                if not chunk:
                    break
                before = stream.answered
                replies = stream.feed(chunk)
                if replies:
                    send_all(conn, replies)
                    sent += stream.answered - before
            except OSError as e:
                log("connection lost: %r" % (e,))
                break
            while stream.requests >= next_gc:
                gc.collect()
                next_gc += gc_every
            while stream.requests >= next_report:
                free = mem_free() if mem_free is not None else None
                if free is not None:
                    log("mem free %d after %d requests" % (free, next_report))
                next_report += mem_every
    finally:
        stream.close()
        try:
            conn.close()
        except OSError:
            pass
    return stream.requests, sent


def _describe(error):
    print_exception = getattr(sys, "print_exception", None)  # MicroPython: show where it failed
    if print_exception is not None:
        print_exception(error)
    return "%s: %s" % (type(error).__name__, error)


def serve_forever(listener, allocator_factory, log, led=None, mem_free=free_memory):
    """Accept one connection at a time, each with a fresh allocator, forever (FR-004, FR-006).

    The LED blinks while waiting and stays on while a simulator is connected. A failure inside
    one connection is logged and the server goes on waiting.
    """
    while True:
        if led is not None:
            led.connected(False)
        try:
            conn, addr = listener.accept()
        except OSError as e:
            log("accept failed: %r" % (e,))
            continue
        name = peer_text(addr)
        if led is not None:
            led.connected(True)
        log("connection from " + name)
        try:
            requests, answered = serve_connection(conn, allocator_factory(), log, mem_free)
        except Exception as e:  # noqa: BLE001 - keep the board serving whatever happened
            log("connection failed: " + _describe(e))
            try:
                conn.close()
            except OSError:
                pass
            gc.collect()
            continue
        log("connection from %s closed: %d requests, %d answered" % (name, requests, answered))
        gc.collect()
