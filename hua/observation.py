"""Allowlist the observation at the System 2 boundary."""

SIDES = ("left", "right")


def _valid(condition):
    if not condition:
        raise ValueError("invalid public observation")


def _numeric(x, *shape):
    if shape:
        _valid(type(x) in (tuple, list) and len(x) == shape[0])
        return [_numeric(v, *shape[1:]) for v in x]
    _valid(type(x) in (float, int) and abs(x) < 1e10)
    return x


def _bit(x):
    _valid(type(x) is int and x in (0, 1))
    return x


def _pose(x):
    return {"xyz_m": _numeric(x["xyz_m"], 3), "quat_wxyz": _numeric(x["quat_wxyz"], 4)}


def _segment(row, joints):
    segment = {
        "actual": _pose(row["actual"]),
        "grip": _bit(row["grip"]),
        **{k: _numeric(row[k]) for k in ("duration_s", "error_mm", "error_deg")},
    }
    if "status" in row:
        _valid(row["status"] in ("partial", "saturated"))
        _valid(
            row["reason"]
            in (
                "tcp_linear_speed",
                "tcp_angular_speed",
                "joint_velocity_limit",
                "unreachable",
                "collision",
            )
        )
        segment.update(status=row["status"], reason=row["reason"])
        if "tcp_limit" in row:
            _valid(row["tcp_limit"] in ("tcp_linear_speed", "tcp_angular_speed"))
            segment["tcp_limit"] = row["tcp_limit"]
        if "joint" in row:
            _valid(row["joint"] in joints)
            peak, limit = (
                _numeric(row["peak_requested_rad_s"]),
                _numeric(row["limit_rad_s"]),
            )
            _valid(peak >= limit > 0)
            segment.update(joint=row["joint"], peak_requested_rad_s=peak, limit_rad_s=limit)
            if "joint_limit_stage" in row:
                _valid(row["joint_limit_stage"] in ("preflight", "execution"))
                segment["joint_limit_stage"] = row["joint_limit_stage"]
    return segment


def _project(state, body):
    """Project every nested field; never serialize the raw backend or its history."""
    version = state["state_version"]
    _valid(type(version) is int and version > 0)
    cams = state["cameras"]
    _valid([c["name"] for c in cams] == ["head", body["hand"] + "_wrist", "side"])
    _valid(state["joint_names"] == body["joints"])
    n = len(body["joints"])
    mode = state["mode"]
    previous = state["previous"]
    _valid(type(previous) is list and len(previous) <= 2)
    observation = {
        "state_version": version,
        "mode": mode,
        "joints_rad": _numeric(state["joints_rad"], n),
        "cameras": [
            {
                "name": c["name"],
                "K": _numeric(c["K"], 3, 3),
                "T_base_at_obs_camera": _numeric(c["T_base_at_obs_camera"], 4, 4),
            }
            for c in cams
        ],
    }
    if body["tool"] == "parallel_jaw":
        observation["opening_m"] = {s: _numeric(state["opening_m"][s]) for s in SIDES}
    observation.update(
        tcp=_pose(state["tcp"]),
        T_wrist_tcp=_numeric(state["T_wrist_tcp"], 4, 4),
        grip={s: _bit(state["grip"][s]) for s in SIDES},
        limits_rad=_numeric(state["limits_rad"], n, 2),
        previous=[_segment(row, body["joints"]) for row in previous],
    )
    if "posture" in body["actions"]:
        _valid(mode in ("walk", "operate", "carry"))
        if "interruption" in state:
            _valid(state["interruption"] == "unsettled_base")
            observation["interruption"] = state["interruption"]
        observation["finger_centers_tcp_m"] = {
            f: _numeric(state["finger_centers_tcp_m"][f], 3)
            for f in ("thumb", "index", "middle", "ring", "pinky")
        }
        segment = state.get("segment")
        if segment is not None:
            _valid(segment["skill"] in ("turn", "forward", "adjust"))
            _valid(
                segment["interruption"]
                in (
                    None,
                    "tracking",
                    "time_limit",
                    "roll",
                    "speed",
                    "height",
                    "unsettled_base",
                )
            )
            observation["segment"] = {
                "skill": segment["skill"],
                "interruption": segment["interruption"],
                "error_mm": _numeric(segment["error_mm"]),
                "error_deg": _numeric(segment["error_deg"]),
                "actual_dx_dy_yaw": _numeric(state["last_walk"], 3),
            }
    else:
        _valid(mode == "operate")
        geometry = state["arm_geometry"]
        observation.update(
            shoulder_xyz_m=_numeric(geometry["shoulder_xyz_m"], 3),
            shoulder_wrist_upper_bound_m=_numeric(geometry["shoulder_wrist_upper_bound_m"]),
        )
    return observation


def observe(state, body):
    """Accept calibrated onboard telemetry and relative odometry in wire format."""
    version = state["state_version"]
    # Reuse the original nested field projection. The adapter already expresses
    # the joint vector in profile order and odometry in the camera-time frame.
    packet = dict(state)
    packet.setdefault("joint_names", body["joints"])
    if body["tool"] == "parallel_jaw":
        packet["arm_geometry"] = state
    elif state.get("segment") is not None:
        packet["last_walk"] = state["segment"]["actual_dx_dy_yaw"]
    obs = _project(packet, body)
    obs["T_current_initial"] = _numeric(state["T_current_initial"], 4, 4)
    if version > 1:
        obs["T_current_previous"] = _numeric(state["T_current_previous"], 4, 4)
    return obs
