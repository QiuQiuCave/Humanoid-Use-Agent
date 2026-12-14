"""Episode-only memory, transformed with the observed motion of the base."""

from collections import deque

from .action import PUBLIC_ERRORS, REJECTION_HISTORY, Rejected, number, require, vector


def _unexecuted(packet):
    """Retain only numeric action parameters and known enums, never raw replies."""
    if not packet:
        return None
    kind = packet["type"]
    fields = {
        "forward": ("distance_m",),
        "adjust": ("dx_m", "dy_m"),
        "turn": ("yaw_rad",),
        "squat": ("drop_m",),
    }
    action = {"type": kind, "state_version": packet["state_version"]}
    try:
        if kind in fields:
            for name in fields[kind]:
                number(packet[name])
                action[name] = packet[name]
        elif kind == "motion":
            require(packet["hand"] in ("left", "right"))
            segments = packet["actions"]
            require(type(segments) is list and 1 <= len(segments) <= 4)
            for segment in segments:
                require(
                    type(segment) is dict
                    and set(segment) == {"xyz_m", "quat_wxyz", "duration_s", "grip"}
                )
                vector(segment["xyz_m"], 3)
                vector(segment["quat_wxyz"], 4)
                number(segment["duration_s"])
                require(type(segment["grip"]) is int and segment["grip"] in (0, 1))
            action.update(hand=packet["hand"], actions=segments)
        elif kind == "posture":
            require(packet["mode"] in ("operate", "carry", "walk"))
            action["mode"] = packet["mode"]
        else:
            return None
        if kind in ("forward", "turn", "adjust", "motion"):
            require(packet["frame"] == "base_at_obs")
            action["frame"] = "base_at_obs"
    except (KeyError, Rejected, OverflowError):
        return None
    return action if action.keys() == packet.keys() else None


class Memory:
    """Episode-local estimates in the latest observed frame. No world map."""

    def __init__(self):
        self.history = deque(maxlen=6)
        self.landmarks = {}
        self.progress = None
        self.refusals = deque(maxlen=REJECTION_HISTORY)

    def reject(self, packet, error):
        # Format failures without a well-shaped action stay in the per-turn
        # error and log. Do not evict a useful proposal with malformed text.
        action = _unexecuted(packet)
        if action is not None:
            self.refusals.append(
                {
                    "error": error if error in PUBLIC_ERRORS else "format",
                    "unexecuted": action,
                }
            )

    def advance(self, transform, version):
        if not self.landmarks:
            return
        # Delay BLAS initialization until the demo CLI has configured its thread count.
        try:
            import numpy as np
        except ImportError:
            np = None  # The standalone protocol and trace viewer also run without NumPy.

        # Match the simulator's matrix multiplication so serialized landmark
        # coordinates in fresh model requests follow the original recordings.
        if np is not None:
            matrix = np.asarray(transform)
        for key, point in list(self.landmarks.items()):
            if version - point["observed_at"] > 6:
                del self.landmarks[key]
            elif np is not None:
                point["xyz_m"] = (matrix[:3, :3] @ point["xyz_m"] + matrix[:3, 3]).tolist()
            else:
                xyz = point["xyz_m"]
                point["xyz_m"] = [
                    sum(a * b for a, b in zip(row[:3], xyz, strict=True)) + row[3]
                    for row in transform[:3]
                ]

    def accept(self, proposal, version):
        self.refusals.clear()
        if "progress" in proposal:
            self.progress = {"observed_at": version, "estimate": proposal["progress"]}
        for point in proposal.get("landmarks", []):
            key = point["label"]
            self.landmarks.pop(key, None)
            if point["confidence"]:
                self.landmarks[key] = {**point, "observed_at": version}
        while len(self.landmarks) > 8:
            del self.landmarks[next(iter(self.landmarks))]
        self.history.append(
            {
                "observed_at": version,
                "submitted": proposal["action"],
                "evidence": proposal["evidence"],
            }
        )

    def feedback(self, observation):
        """Attach only the measured prefix, with an explicit reference version."""
        last = self.history[-1]
        kind = last["submitted"]["type"]
        receipt = {
            "measured_at": observation["state_version"],
            "mode": observation["mode"],
        }
        if kind == "motion":
            receipt["segments"] = observation["previous"]
            # A packet may contain up to four targets. The gate truncates
            # to two or to the first change in grip, whichever comes first.
            count = len(receipt["segments"])
            submitted = last["submitted"]
            if count > len(submitted["actions"]):
                raise ValueError("unexpected number of executed segments")
            last["submitted"] = {
                **submitted,
                "actions": submitted["actions"][:count],
            }
            for i, segment in enumerate(receipt["segments"], 1):
                if "status" in segment:
                    receipt.update(
                        status=segment["status"],
                        reason=segment["reason"],
                        affected_segment=i,
                        requested_duration_s=submitted["actions"][i - 1]["duration_s"],
                    )
                    if count < len(submitted["actions"]):
                        receipt["unexecuted_segments"] = len(submitted["actions"]) - count
        if "segment" in observation:
            receipt["segment"] = observation["segment"]
            if observation["segment"]["interruption"] == "unsettled_base":
                receipt.update(status="partial", reason="unsettled_base")
        if "interruption" in observation:
            receipt.update(status="partial", reason=observation["interruption"])
        last["receipt"] = receipt

    def public(self):
        return {
            "progress": self.progress,
            "landmarks": list(self.landmarks.values()),
            "history": list(self.history),
            **({"preflight_rejections": list(self.refusals)} if self.refusals else {}),
        }
