# Interface Contract: server pieces (library use)

```text
elevator_core.protocol:                      # MicroPython subset, shared with firmware (008)
    class StreamSession:
        StreamSession(allocator, on_error=None)
        .feed(chunk: bytes) -> bytes         # replies for complete lines, in order; b"" if none
        .close() -> None                     # leftover partial line -> on_error, dropped
        .requests: int, .answered: int

algo_server.server:
    make_allocator(name="smart", use_priority=True, use_capacity=True) -> Allocator   # new each call
    describe(name, use_priority, use_capacity) -> str     # "smart", "smart, no priority", "nearest"
    class TcpAlgorithmServer:
        TcpAlgorithmServer(allocator_factory, host="0.0.0.0", port=5000, log=None)
        .bind() -> None                      # raises OSError if the address is unavailable
        .address -> (host, port)             # actual port after bind
        .serve_forever() -> None             # one connection at a time, until stop()
        .stop() -> None                      # thread-safe; serve_forever returns within ~0.2 s
        .close() -> None

algo_server.cli:
    main(argv: list[str] | None = None) -> int     # console script `algo-server`
```

**Wire guarantees** (D13): UTF-8 JSON, one object per line; replies are written only for
`Request` messages, as `{"request_id": …, "elevator_id": …}` followed by a newline.
