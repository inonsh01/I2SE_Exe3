"""Traffic patterns, the lobby rule and the table of valid floor pairs (research R4).

Design: decision D3 (trip mixes), contract §13 rule 6 (valid pairs).
"""
from elevator_core.rules import floors_from_contract


def lobby_floor(config):
    """The lobby: metadata.lobby_floor, else floor 0 if it exists, else the lowest floor (FR-009)."""
    building = config["building"]
    metadata = building.get("metadata") or {}
    if metadata.get("lobby_floor") is not None:
        return metadata["lobby_floor"]
    floors = floors_from_contract(building["floors"])
    return 0 if 0 in floors else min(floors)


class TripTable:
    """Every valid (src, dst) pair of a building, split by trip kind. Lists are sorted.

    A pair is valid when src != dst and at least one elevator serves both floors.
    """

    def __init__(self, config):
        self.lobby = lobby_floor(config)
        pairs = set()
        for elevator in config["building"]["elevators"]:
            served = sorted(floors_from_contract(elevator["floors"]))
            for a in served:
                for b in served:
                    if a != b:
                        pairs.add((a, b))
        if not pairs:
            raise ValueError("no valid trip: no elevator serves two different floors")
        lobby = self.lobby
        self.any = sorted(pairs)
        self.from_lobby = [p for p in self.any if p[0] == lobby]
        self.to_lobby = [p for p in self.any if p[1] == lobby]
        self.between = [p for p in self.any if lobby not in p]

    def pairs(self, kind):
        """The list of pairs for a trip kind: from_lobby, to_lobby, between or any."""
        return getattr(self, kind)


class TrafficPattern:
    """A named mix of trip kinds. `shares` is a list of (kind, share) summing to 1."""

    def __init__(self, name, shares):
        self.name = name
        self.shares = shares

    def pick_trip(self, u_kind, u_pair, trips):
        """Pick a (src, dst) from two uniform numbers in [0, 1) and a TripTable (research R4)."""
        kinds = [(kind, share) for kind, share in self.shares if trips.pairs(kind)]
        total = sum(share for _, share in kinds)
        target = u_kind * total
        chosen = kinds[-1][0]
        cumulative = 0.0
        for kind, share in kinds:
            cumulative += share
            if target < cumulative:
                chosen = kind
                break
        pairs = trips.pairs(chosen)
        return pairs[int(u_pair * len(pairs))]


# Trip mixes from decision D3.
PATTERNS = {
    "up_peak": TrafficPattern("up_peak", [("from_lobby", 0.85), ("between", 0.10), ("to_lobby", 0.05)]),
    "down_peak": TrafficPattern("down_peak", [("from_lobby", 0.05), ("between", 0.10), ("to_lobby", 0.85)]),
    "lunch": TrafficPattern("lunch", [("from_lobby", 0.40), ("between", 0.20), ("to_lobby", 0.40)]),
    "interfloor": TrafficPattern("interfloor", [("any", 1.0)]),
}

_BY_BUILDING_TYPE = {"office": "up_peak", "residential": "down_peak"}


def pattern_for(building_type):
    """Default pattern for a building type (FR-008): office, residential, else interfloor."""
    return PATTERNS[_BY_BUILDING_TYPE.get(building_type, "interfloor")]
