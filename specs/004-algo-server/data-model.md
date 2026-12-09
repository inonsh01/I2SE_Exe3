# Data Model: Algorithm Server (004)

Everything on the wire is a contract message (P1). The classes below are internal.

## StreamSession (`elevator_core.protocol`, MicroPython subset)

| Field | Type | Notes |
|---|---|---|
| `session` | `AlgorithmSession` | routes decoded messages to the allocator (001) |
| `buffer` | `LineBuffer` | reassembles lines from chunks (001) |
| `requests` | int | number of `Request` messages received |
| `answered` | int | number of `Response` lines produced |

- **`feed(chunk)`:** handles every complete line in order. Returns the encoded replies joined
  into one `bytes` value (`b""` if there are none).
- **`close()`:** if a partial line is left, reports it through `on_error` and drops it.

## TcpAlgorithmServer (`algo_server.server`)

| Field | Type | Notes |
|---|---|---|
| `allocator_factory` | callable → Allocator | called once per connection (FR-007) |
| `host`, `port` | str, int | `port` 0 means "pick a free port" |
| `address` | (str, int) | the actual address, after `bind()` |
| `log` | callable(str) | see research R4 |

- **Life cycle:** `bind()` → `serve_forever()`, which runs until `stop()` is called from another
  thread or Ctrl+C. Then `close()`.

## Algorithm choice (`algo_server.server.make_allocator`)

| Field | Values | Notes |
|---|---|---|
| `name` | `smart` (default), `nearest` | keys of `ALGORITHMS` |
| `use_priority`, `use_capacity` | bool, default True | passed only to `smart` (research R3) |
