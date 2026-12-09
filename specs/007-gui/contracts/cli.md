# Contract: `replay` command

```
replay --config <path> --output <path> [--compare <output2>] [--speed X]
       [--screenshot <png> [--at T]]
```

- Opens a window and plays the run. With `--compare`, two runs play side by side.
- `--speed` sets the starting speed. It must be one of 0.5, 1, 2, 5, 10, 20, 50, 100 (default 10).
- `--screenshot PNG --at T` draws the frame at time T (default 0) without a window, writes the
  PNG, prints `wrote PNG`, and exits.

Keys: Space play/pause · ←/→ ±10 s (Shift ±60 s) · ↑/↓ speed · Home or R restart · click the bar to
seek · Esc or Q quit.

Exit codes: 0 done, 2 invalid options or files (`replay: error: …`).
