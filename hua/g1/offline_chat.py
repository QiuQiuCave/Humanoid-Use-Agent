"""Two scripted kitchen goals for testing the browser without a model.

python -m hua.g1 chat --replay
Send "Pick up the red can." (拿起红罐), then "Now put it on the upper shelf."
(把它放到上层). Reset the scene to repeat. All motion comes from S1-A-T5.
"""

import json

from ..action import canonical
from .runtime import SCENARIOS, _demo_reply, _reference

_PICK = {"pick up the red can", "pick up the can", "拿起红罐", "拿起红色易拉罐"}
_PLACE = {
    "now put it on the upper shelf",
    "put it on the upper shelf",
    "把它放到上层",
    "放到上层",
}


class KitchenReplay:
    """Select by public observation version so discarded replies and resets never skip steps."""

    display_name = "Offline replay · S1-A-T5"
    recorded = True

    def __init__(self):
        self.reference = _reference(SCENARIOS["kitchen"])

    def respond(self, request):
        packet = json.loads(request.payload)
        observation = packet["observation"]
        version = observation["state_version"]
        task = packet["task"].strip().casefold().rstrip(".。!！")
        # The can has been lifted at action 11 in Motion and action 5 in Anchor.
        anchor = "body" not in packet
        after_lift = 6 if anchor else 12

        def stop(message, kind="abort"):
            action = {"type": kind, "state_version": version}
            reply = {"action": action, "evidence": self.display_name, "progress": message}
            if not anchor:
                reply["landmarks"] = []
                if kind == "abort":
                    action["reason"] = message
            return canonical(reply)

        history = packet.get("history", [])
        if packet.get("error") or (history and history[-1]["result"] != "accepted"):
            return stop("Replay action rejected. Reset the scene. 动作被拒绝，请重置场景。")
        if task in _PICK and version == after_lift:
            return stop(
                "Next, send “Now put it on the upper shelf.” 请输入“把它放到上层”。", "finish"
            )
        if version < after_lift and task not in _PICK:
            return stop("Send “Pick up the red can.” 请输入“拿起红罐”。")
        if version >= after_lift and task not in _PLACE:
            return stop("Send “Now put it on the upper shelf.” 请输入“把它放到上层”。")

        if anchor:
            from .anchor.episode import reference

            return canonical(reference()["replies"][version - 1])
        return _demo_reply(self.reference, version, observation)
