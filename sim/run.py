"""FixCheck MuJoCo SO-101 + Framework Laptop 13 full disassembly/swap/reassembly plant.

Connects to `rua serve` via the Unix plant & camera sockets and exposes a local
HTTP control server on 127.0.0.1:8794 with GET /status and POST /reset.
"""
from __future__ import annotations

import io
import json
import math
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import cyclopts
import numpy as np
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
MUJOCO_SIM_DIR = REPO_ROOT / "third_party/rua/examples/mujoco_sim"
if str(MUJOCO_SIM_DIR) not in sys.path:
    sys.path.insert(0, str(MUJOCO_SIM_DIR))

from arm_config import load_server_arms  # noqa: E402
from camera_server import CAMERA_SOCKET_NAME, CameraServer  # noqa: E402
from mujoco_runtime import mujoco  # noqa: E402
from scene import (  # noqa: E402
    WRIST_CAMERA_NAME,
    build_scene,
    command_delay_seconds,
    scene_name,
)
from settings import MujocoSettings  # noqa: E402
from sim_plant import PlantArm, serve_plants  # noqa: E402

SIM_FRAME_WIDTH = 960
SIM_FRAME_HEIGHT = 720
SIM_ENV_PATH = REPO_ROOT / "sim/environment.xml"

# Initial scene coordinates for deterministic one-click reset
INITIAL_SWOLLEN_POS = np.array([0.180, 0.0, 0.0065], dtype=float)
INITIAL_FRESH_POS = np.array([0.205, 0.150, 0.0075], dtype=float)
INITIAL_DRIVER_POS = np.array([0.115, 0.135, 0.034], dtype=float)
IDENTITY_QUAT = np.array([1.0, 0.0, 0.0, 0.0], dtype=float)

# Workbench targets
HAZARD_TRAY_XY = np.array([0.180, -0.145], dtype=float)
LAPTOP_BAY_XY = np.array([0.180, 0.0], dtype=float)
TOOL_DOCK_XY = np.array([0.115, 0.135], dtype=float)

NUM_SCREWS = 5
SCREW_MAX_Z = 0.014


def workbench_overview_camera() -> mujoco.MjvCamera:
    camera = mujoco.MjvCamera()
    mujoco.mjv_defaultCamera(camera)
    camera.lookat[:] = [0.165, 0.0, 0.042]
    camera.distance = 0.58
    camera.azimuth = 148.0
    camera.elevation = -34.0
    return camera


class WorkbenchController:
    """Manages Torx T5 screw coupling, battery connector, cover latch, grasp assist, and reset."""

    def __init__(self, model: mujoco.MjModel, data: mujoco.MjData, arm_name: str = "arm") -> None:
        self.model = model
        self.data = data
        self.arm_name = arm_name
        self._lock = threading.Lock()
        self._reset_requested = False

        # Cover hinge
        self.cover_joint_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "cover_hinge")
        self.cover_qpos_adr = int(model.jnt_qposadr[self.cover_joint_id])
        self.cover_dof_adr = int(model.jnt_dofadr[self.cover_joint_id])

        # Battery connector slide joint (0 = plugged, 0.014 = unplugged)
        self.conn_joint_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "battery_connector_joint")
        self.conn_qpos_adr = int(model.jnt_qposadr[self.conn_joint_id])
        self.conn_dof_adr = int(model.jnt_dofadr[self.conn_joint_id])
        self.conn_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "connector_site")

        # 5 Captive Torx T5 fasteners
        self.screw_z_adrs: list[int] = []
        self.screw_z_dofs: list[int] = []
        self.screw_rot_adrs: list[int] = []
        self.screw_rot_dofs: list[int] = []
        self.screw_sites: list[int] = []
        for idx in range(NUM_SCREWS):
            z_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, f"screw_{idx}_z")
            r_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, f"screw_{idx}_rot")
            s_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, f"screw_{idx}_site")
            self.screw_z_adrs.append(int(model.jnt_qposadr[z_id]))
            self.screw_z_dofs.append(int(model.jnt_dofadr[z_id]))
            self.screw_rot_adrs.append(int(model.jnt_qposadr[r_id]))
            self.screw_rot_dofs.append(int(model.jnt_dofadr[r_id]))
            self.screw_sites.append(s_id)

        # Free bodies: Torx T5 driver, swollen battery, fresh battery
        self.driver_jnt_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "t5_driver_joint")
        self.driver_qpos_adr = int(model.jnt_qposadr[self.driver_jnt_id])
        self.driver_dof_adr = int(model.jnt_dofadr[self.driver_jnt_id])
        self.driver_grip_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "t5_grip_site")
        self.driver_tip_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "t5_tip_site")

        self.swollen_jnt_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "swollen_battery_joint")
        self.swollen_qpos_adr = int(model.jnt_qposadr[self.swollen_jnt_id])
        self.swollen_dof_adr = int(model.jnt_dofadr[self.swollen_jnt_id])

        self.fresh_jnt_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "fresh_battery_joint")
        self.fresh_qpos_adr = int(model.jnt_qposadr[self.fresh_jnt_id])
        self.fresh_dof_adr = int(model.jnt_dofadr[self.fresh_jnt_id])

        self.cover_tab_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "cover_tab_site")
        self.swollen_tab_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "swollen_tab_site")
        self.fresh_tab_site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "fresh_tab_site")

        # Gripper & wrist_roll joints on SO-101
        self.gripper_jnt_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, scene_name(arm_name, "gripper"))
        self.gripper_qpos_adr = int(model.jnt_qposadr[self.gripper_jnt_id]) if self.gripper_jnt_id >= 0 else -1

        self.wrist_roll_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, scene_name(arm_name, "wrist_roll"))
        self.wrist_roll_adr = int(model.jnt_qposadr[self.wrist_roll_id]) if self.wrist_roll_id >= 0 else -1
        self._last_wrist_roll: float | None = None

        self.jaw_body_id = -1
        for candidate in (
            scene_name(arm_name, "moving_jaw_so101_v1"),
            scene_name(arm_name, "gripper_frame_link"),
            scene_name(arm_name, "gripper"),
        ):
            bid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, candidate)
            if bid >= 0:
                self.jaw_body_id = bid
                break

        self.held_item: str | None = None  # "t5_driver" | "cover" | "connector" | "swollen" | "fresh"
        self._was_open: bool = False
        self._cover_latched_open: bool = False
        self._connector_unplugged: bool = False
        self._screw_targets: list[float] = [0.0] * NUM_SCREWS

    def request_reset(self) -> None:
        with self._lock:
            self._reset_requested = True

    def _apply_reset(self) -> None:
        self.held_item = None
        self._was_open = False
        self._cover_latched_open = False
        self._connector_unplugged = False
        self._screw_targets = [0.0] * NUM_SCREWS
        self._last_wrist_roll = None

        self.data.qpos[self.cover_qpos_adr] = 0.0
        self.data.qvel[self.cover_dof_adr] = 0.0

        self.data.qpos[self.conn_qpos_adr] = 0.0
        self.data.qvel[self.conn_dof_adr] = 0.0

        for i in range(NUM_SCREWS):
            self.data.qpos[self.screw_z_adrs[i]] = 0.0
            self.data.qvel[self.screw_z_dofs[i]] = 0.0
            self.data.qpos[self.screw_rot_adrs[i]] = 0.0
            self.data.qvel[self.screw_rot_dofs[i]] = 0.0

        self.data.qpos[self.driver_qpos_adr : self.driver_qpos_adr + 3] = INITIAL_DRIVER_POS
        self.data.qpos[self.driver_qpos_adr + 3 : self.driver_qpos_adr + 7] = IDENTITY_QUAT
        self.data.qvel[self.driver_dof_adr : self.driver_dof_adr + 6] = 0.0

        self.data.qpos[self.swollen_qpos_adr : self.swollen_qpos_adr + 3] = INITIAL_SWOLLEN_POS
        self.data.qpos[self.swollen_qpos_adr + 3 : self.swollen_qpos_adr + 7] = IDENTITY_QUAT
        self.data.qvel[self.swollen_dof_adr : self.swollen_dof_adr + 6] = 0.0

        self.data.qpos[self.fresh_qpos_adr : self.fresh_qpos_adr + 3] = INITIAL_FRESH_POS
        self.data.qpos[self.fresh_qpos_adr + 3 : self.fresh_qpos_adr + 7] = IDENTITY_QUAT
        self.data.qvel[self.fresh_dof_adr : self.fresh_dof_adr + 6] = 0.0

        mujoco.mj_forward(self.model, self.data)

    def _gripper_tip_pos(self) -> np.ndarray | None:
        if self.jaw_body_id < 0:
            return None
        return np.array(self.data.xpos[self.jaw_body_id], dtype=float)

    def _dock_driver_if_near(self) -> None:
        pos = self.data.qpos[self.driver_qpos_adr : self.driver_qpos_adr + 3]
        if float(np.linalg.norm(pos[:2] - TOOL_DOCK_XY)) < 0.065:
            self.data.qpos[self.driver_qpos_adr : self.driver_qpos_adr + 3] = INITIAL_DRIVER_POS
            self.data.qpos[self.driver_qpos_adr + 3 : self.driver_qpos_adr + 7] = IDENTITY_QUAT
            self.data.qvel[self.driver_dof_adr : self.driver_dof_adr + 6] = 0.0

    def step_hook(self) -> None:
        with self._lock:
            if self._reset_requested:
                self._apply_reset()
                self._reset_requested = False
                return

        # Keep screw Z positions stable against gravity
        for i in range(NUM_SCREWS):
            self.data.qpos[self.screw_z_adrs[i]] = self._screw_targets[i]
            self.data.qvel[self.screw_z_dofs[i]] = 0.0

        # Keep battery connector seated at its last latched state
        if self.held_item != "connector":
            self.data.qpos[self.conn_qpos_adr] = 0.013 if self._connector_unplugged else 0.0
            self.data.qvel[self.conn_dof_adr] = 0.0

        # Keep T5 driver upright in dock when docked
        if self.held_item != "t5_driver":
            self._dock_driver_if_near()

        if self.gripper_qpos_adr < 0:
            return
        tip = self._gripper_tip_pos()
        if tip is None:
            return

        wrist_roll = float(self.data.qpos[self.wrist_roll_adr]) if self.wrist_roll_adr >= 0 else 0.0
        delta_roll = 0.0 if self._last_wrist_roll is None else (wrist_roll - self._last_wrist_roll)
        self._last_wrist_roll = wrist_roll

        gripper_angle = float(self.data.qpos[self.gripper_qpos_adr])
        is_closed = gripper_angle < 0.28

        if self._cover_latched_open and self.held_item != "cover":
            self.data.qpos[self.cover_qpos_adr] = 1.40
            self.data.qvel[self.cover_dof_adr] = 0.0
        elif not self._cover_latched_open and self.held_item != "cover":
            self.data.qpos[self.cover_qpos_adr] = 0.0
            self.data.qvel[self.cover_dof_adr] = 0.0

        if not is_closed:
            if self.held_item == "t5_driver":
                self._dock_driver_if_near()
            self.held_item = None
            self._was_open = True
            return

        if self.held_item is None and not self._was_open:
            return

        # Acquire nearest graspable target when gripper closes nearby
        if self.held_item is None:
            self._was_open = False
            cover_open = float(self.data.qpos[self.cover_qpos_adr]) > 0.45
            candidates: list[tuple[str, np.ndarray, float]] = [
                ("t5_driver", self.data.site_xpos[self.driver_grip_site], 0.085),
                ("cover", self.data.site_xpos[self.cover_tab_site], 0.18 if self._cover_latched_open else 0.095),
            ]
            if cover_open:
                candidates.append(("connector", self.data.site_xpos[self.conn_site], 0.070))
                candidates.append(("swollen", self.data.site_xpos[self.swollen_tab_site], 0.090))
            candidates.append(("fresh", self.data.site_xpos[self.fresh_tab_site], 0.095))

            best_name = None
            best_dist = 999.0
            if self._cover_latched_open and tip[2] > 0.115 and abs(tip[1]) < 0.055:
                best_name = "cover"
            else:
                for name, pos, limit in candidates:
                    d = float(np.linalg.norm(tip - pos))
                    if d < limit and d < best_dist:
                        best_dist = d
                        best_name = name
            self.held_item = best_name
        if self.held_item == "t5_driver":
            # Seat T5 bit tip directly into screw head when arm descends to z=0.072m
            driver_pos = np.array([tip[0], tip[1], max(tip[2] - 0.056, 0.045)], dtype=float)
            self.data.qpos[self.driver_qpos_adr : self.driver_qpos_adr + 3] = driver_pos
            # Spin driver around Z with wrist_roll so operator sees the driver turning!
            half_r = 0.5 * wrist_roll
            self.data.qpos[self.driver_qpos_adr + 3 : self.driver_qpos_adr + 7] = [
                math.cos(half_r),
                0.0,
                0.0,
                math.sin(half_r),
            ]
            self.data.qvel[self.driver_dof_adr : self.driver_dof_adr + 6] = 0.0

            # Couple wrist_roll to nearest T5 fastener when driver tip is over a screw
            if abs(delta_roll) > 1e-5 and not self._cover_latched_open:
                bit_tip = self.data.site_xpos[self.driver_tip_site]
                for i in range(NUM_SCREWS):
                    s_pos = self.data.site_xpos[self.screw_sites[i]]
                    xy_dist = float(np.linalg.norm(bit_tip[:2] - s_pos[:2]))
                    z_dist = abs(float(bit_tip[2] - s_pos[2]))
                    if xy_dist < 0.032 and z_dist < 0.055:
                        # Negative delta_roll (CCW) unscrews (+Z), positive (CW) fastens (-Z)
                        self.data.qpos[self.screw_rot_adrs[i]] += delta_roll * 3.0
                        self._screw_targets[i] = float(
                            np.clip(self._screw_targets[i] - delta_roll * 0.0085, 0.0, SCREW_MAX_Z)
                        )
                        self.data.qpos[self.screw_z_adrs[i]] = self._screw_targets[i]
                        break

        elif self.held_item == "cover":
            hinge_pos = np.array([0.2721, 0.0, 0.011], dtype=float)
            dx = max(hinge_pos[0] - tip[0], 0.01)
            dz = max(tip[2] - hinge_pos[2], 0.0)
            target_angle = float(np.clip(math.atan2(dz, dx) * 1.45, 0.0, 1.50))
            if tip[0] < 0.195 and tip[2] < 0.132:
                target_angle = 0.0
                self._cover_latched_open = False
            current = float(self.data.qpos[self.cover_qpos_adr])
            new_angle = current + 0.35 * (target_angle - current)
            if target_angle == 0.0 and new_angle < 0.25:
                new_angle = 0.0
            self.data.qpos[self.cover_qpos_adr] = new_angle
            self.data.qvel[self.cover_dof_adr] = 0.0
            if new_angle > 0.65 and tip[0] >= 0.195:
                self._cover_latched_open = True
            elif new_angle < 0.35:
                self._cover_latched_open = False

        elif self.held_item == "connector":
            # Pull toward -X (<0.198) unplugs; push toward +X (>0.204) plugs back in
            slide = float(np.clip((0.207 - tip[0]) * 0.9, 0.0, 0.014))
            self.data.qpos[self.conn_qpos_adr] = slide
            self.data.qvel[self.conn_dof_adr] = 0.0
            if slide > 0.008:
                self._connector_unplugged = True
            elif slide < 0.004:
                self._connector_unplugged = False

        elif self.held_item == "swollen":
            target = np.array([tip[0], tip[1], max(tip[2] - 0.042, 0.0062)], dtype=float)
            self.data.qpos[self.swollen_qpos_adr : self.swollen_qpos_adr + 3] = target
            self.data.qpos[self.swollen_qpos_adr + 3 : self.swollen_qpos_adr + 7] = IDENTITY_QUAT
            self.data.qvel[self.swollen_dof_adr : self.swollen_dof_adr + 6] = 0.0

        elif self.held_item == "fresh":
            target = np.array([tip[0], tip[1], max(tip[2] - 0.042, 0.0062)], dtype=float)
            self.data.qpos[self.fresh_qpos_adr : self.fresh_qpos_adr + 3] = target
            self.data.qpos[self.fresh_qpos_adr + 3 : self.fresh_qpos_adr + 7] = IDENTITY_QUAT
            self.data.qvel[self.fresh_dof_adr : self.fresh_dof_adr + 6] = 0.0

    def status(self) -> dict[str, Any]:
        cover_angle = float(self.data.qpos[self.cover_qpos_adr])
        swollen_pos = self.data.qpos[self.swollen_qpos_adr : self.swollen_qpos_adr + 3].copy()
        fresh_pos = self.data.qpos[self.fresh_qpos_adr : self.fresh_qpos_adr + 3].copy()
        driver_pos = self.data.qpos[self.driver_qpos_adr : self.driver_qpos_adr + 3].copy()

        fasteners_removed = sum(1 for z in self._screw_targets if z > 0.006)
        fasteners_fastened = sum(1 for z in self._screw_targets if z < 0.003)
        cover_open = cover_angle > 0.55
        swollen_in_hazard = float(np.linalg.norm(swollen_pos[:2] - HAZARD_TRAY_XY)) < 0.065
        fresh_in_bay = float(np.linalg.norm(fresh_pos[:2] - LAPTOP_BAY_XY)) < 0.065
        driver_docked = float(np.linalg.norm(driver_pos[:2] - TOOL_DOCK_XY)) < 0.065 and self.held_item != "t5_driver"
        connector_plugged = not self._connector_unplugged

        repair_complete = (
            swollen_in_hazard
            and fresh_in_bay
            and connector_plugged
            and not cover_open
            and fasteners_fastened == NUM_SCREWS
            and driver_docked
        )

        if repair_complete:
            phase = "completed"
        elif fresh_in_bay and not cover_open and fasteners_fastened < NUM_SCREWS:
            phase = "fastening_chassis"
        elif fresh_in_bay and cover_open:
            phase = "closing_cover"
        elif swollen_in_hazard:
            phase = "seating_replacement"
        elif cover_open and self._connector_unplugged:
            phase = "extracting_swollen_battery"
        elif cover_open:
            phase = "disconnecting_battery"
        elif fasteners_removed > 0:
            phase = "unscrewing_fasteners"
        else:
            phase = "ready"

        return {
            "ready": True,
            "scene": "framework-laptop-13-battery-swap",
            "phase": phase,
            "fasteners_removed": fasteners_removed,
            "fasteners_fastened": fasteners_fastened,
            "fasteners_total": NUM_SCREWS,
            "driver_held": self.held_item == "t5_driver",
            "driver_docked": driver_docked,
            "cover_angle_rad": round(cover_angle, 3),
            "cover_open": cover_open,
            "connector_unplugged": self._connector_unplugged,
            "swollen_removed": swollen_in_hazard,
            "replacement_seated": fresh_in_bay,
            "repair_complete": repair_complete,
            "held_item": self.held_item,
            "swollen_pos": [round(float(x), 4) for x in swollen_pos],
            "fresh_pos": [round(float(x), 4) for x in fresh_pos],
        }


def start_control_http_server(controller: WorkbenchController, port: int = 8794) -> HTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            if self.path == "/status":
                self._send_json(200, controller.status())
            else:
                self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path == "/reset":
                controller.request_reset()
                self._send_json(200, {"ok": True, "reset": True})
            else:
                self._send_json(404, {"error": "not found"})

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = HTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


command_line = cyclopts.App(help="FixCheck Framework Laptop 13 + SO-101 MuJoCo simulator")


@command_line.default
def main(
    socket_directory: Path,
    *,
    control_port: int = 8794,
    timestep_seconds: float | None = None,
) -> None:
    configs = load_server_arms(socket_directory)
    settings = MujocoSettings(
        environment=SIM_ENV_PATH,
        timestep_seconds=timestep_seconds if timestep_seconds is not None else 0.002,
    )
    model, data = build_scene(configs, settings)
    arm_key = next(iter(configs.keys()))
    for jname, val in (
        ("shoulder_pan", 0.0),
        ("shoulder_lift", -0.85),
        ("elbow_flex", 0.75),
        ("wrist_flex", 1.1),
        ("wrist_roll", 0.0),
        ("gripper", 0.6),
    ):
        jid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, scene_name(arm_key, jname))
        if jid >= 0:
            data.qpos[int(model.jnt_qposadr[jid])] = val
        aid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_ACTUATOR, scene_name(arm_key, jname))
        if aid >= 0:
            data.ctrl[aid] = val
    mujoco.mj_forward(model, data)

    controller = WorkbenchController(model, data, arm_name=arm_key)
    http_server = start_control_http_server(controller, port=control_port)

    renderer: mujoco.Renderer | None = None
    wrist_cameras = {
        (WRIST_CAMERA_NAME if len(configs) == 1 else scene_name(arm, WRIST_CAMERA_NAME)): scene_name(
            arm, WRIST_CAMERA_NAME
        )
        for arm in configs
    }
    camera_views: dict[str, mujoco.MjvCamera | str] = {
        "overview": workbench_overview_camera(),
        **wrist_cameras,
    }

    def render(camera: str) -> bytes:
        nonlocal renderer
        if renderer is None:
            renderer = mujoco.Renderer(model, height=SIM_FRAME_HEIGHT, width=SIM_FRAME_WIDTH)
        renderer.update_scene(data, camera=camera_views[camera])
        encoded = io.BytesIO()
        Image.fromarray(renderer.render()).save(encoded, format="JPEG", quality=88)
        return encoded.getvalue()

    cameras = CameraServer(
        socket_directory / CAMERA_SOCKET_NAME,
        sorted(camera_views),
        render,
    )
    arms = {}
    for arm, config in configs.items():
        if config.sim_plant is None:
            raise ValueError(f"{arm}: server did not configure a simulator plant")
        scene_joints = [scene_name(arm, name) for name in config.server.joint_names]
        gripper = (
            scene_name(arm, settings.gripper_joint)
            if config.simulation_model.gripper_force_fraction is not None
            else None
        )
        arms[arm] = PlantArm(
            joint_names=scene_joints,
            controller_joint_names=config.driven_joints,
            actuator_names=scene_joints,
            gripper_joint=gripper,
            gripper_actuator=gripper,
            effort_per_newton_metre=config.simulation_model.effort_per_newton_metre(
                settings.rated_actuator_force
            ),
            reported_load_percent_per_radian_of_lead=config.reported_load_percent_per_radian_of_lead,
            command_delay_seconds=command_delay_seconds(model, arm),
            step_timeout_seconds=config.sim_plant.reply_timeout_seconds,
        )

    def after_step() -> None:
        controller.step_hook()
        cameras.serve_pending()

    print(f"FixCheck MuJoCo workbench ready (control http://127.0.0.1:{control_port})", flush=True)
    try:
        serve_plants(model, data, arms, socket_directory, after_step=after_step)
    finally:
        http_server.shutdown()
        cameras.close()
        if renderer is not None:
            renderer.close()


if __name__ == "__main__":
    command_line()
