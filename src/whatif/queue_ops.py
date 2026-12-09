"""Removing one trip's stops from a LOOK queue (011 research R4)."""
from elevator_core.rules import IDLE, LookQueue


def _collapse(stops):
    """Drop a stop equal to the one before it (left behind when a stop between them goes)."""
    out = []
    for floor in stops:
        if not out or out[-1] != floor:
            out.append(floor)
    return out


def _valid(stops, others, on_board_dsts):
    queue = LookQueue(stops)
    return (all(queue.serves(src, dst) for src, dst in others)
            and all(dst in stops for dst in on_board_dsts))


def without_trip(queue, src, dst, others, on_board_dsts):
    """A new queue without the trip's src and dst stops, where no other passenger needs them.

    `others` are the other waiting trips (src, dst), which must still be served
    (LookQueue.serves); `on_board_dsts` must stay in the queue. The head (the next stop) is never
    removed. Of all the removals that keep everyone served, the one removing the most stops wins
    (the earliest stops on a tie). `queue` is not changed.
    """
    stops = queue.as_list()
    src_options = [None] + [i for i in range(1, len(stops)) if stops[i] == src]
    dst_options = [None] + [j for j in range(1, len(stops)) if stops[j] == dst]
    best, best_removed = stops, 0
    for i in src_options:
        for j in dst_options:
            if i is not None and j is not None and j <= i:
                continue  # the drop-off comes after the pickup
            gone = [k for k in (i, j) if k is not None]
            if len(gone) <= best_removed:
                continue
            candidate = _collapse([f for k, f in enumerate(stops) if k not in gone])
            if _valid(candidate, others, on_board_dsts):
                best, best_removed = candidate, len(gone)
    return LookQueue(best, queue.direction if best else IDLE)
