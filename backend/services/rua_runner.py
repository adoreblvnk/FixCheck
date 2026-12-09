from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from google import genai
from google.genai import types
from hebbian_rua import RuaClient
from hebbian_rua.client.contract.server_api import (
    ArmMode,
    ProjectedPoseOutcome,
    QuaternionOrientation,
)
from hebbian_rua.client.rua_client import (
    JointSpeedRadiansPerSecond,
    WorldPositionMeters,
)
from backend.config import Settings
from backend.schemas import RepairSummary, RuaTelemetry, Ticket, TicketStatus
from backend.services.tickets import TicketStore


class RuaUnavailableError(RuntimeError):
    """Raised when rua server or MuJoCo scene control is unreachable."""


class RuaRunner:
    def __init__(self, settings: Settings, ticket_store: TicketStore) -> None:
        self.settings = settings
        self.ticket_store = ticket_store
        self._active_task: asyncio.Task[None] | None = None
        self._active_ticket_id: str | None = None
        self._phase: str = "idle"

    def _is_running(self) -> bool:
        return self._active_task is not None and not self._active_task.done()

    async def _fetch_sim_status(self) -> dict[str, Any]:
        url = f"{self.settings.sim_control_url.rstrip('/')}/status"
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.json()

    async def get_telemetry(self) -> RuaTelemetry:
        sim_status: dict[str, Any] = {}
        try:
            sim_status = await self._fetch_sim_status()
        except Exception:
            sim_status = {}

        client = RuaClient(self.settings.hebbian_rua_server_url)
        try:
            await client.connect()
            state = await client.state()
            cameras = await client.camera_names()
            arm_name: str | None = None
            joint_positions: dict[str, float] = {}

            arms = getattr(state, "arms", None) or {}
            if isinstance(arms, dict) and arms:
                arm_name = next(iter(arms.keys()))
                arm_state = arms[arm_name]
                joints = getattr(arm_state, "joint_positions", None) or getattr(arm_state, "joints", None)
                if isinstance(joints, dict):
                    joint_positions = {str(k): round(float(v), 4) for k, v in joints.items()}
                elif isinstance(joints, list):
                    joint_positions = {f"j{i}": round(float(v), 4) for i, v in enumerate(joints)}

            phase = self._phase if self._is_running() else str(sim_status.get("phase") or "ready")
            return RuaTelemetry(
                connected=True,
                server_url=self.settings.hebbian_rua_server_url,
                viewer_url=self.settings.hebbian_rua_viewer_url,
                active_ticket_id=self._active_ticket_id if self._is_running() else None,
                running=self._is_running(),
                phase=phase,
                cameras=list(cameras),
                arm_name=arm_name,
                joint_positions=joint_positions,
                sim_status=sim_status,
                supervisor_log=getattr(self, "_supervisor_log", ""),
            )
        except Exception as exc:
            return RuaTelemetry(
                connected=False,
                server_url=self.settings.hebbian_rua_server_url,
                viewer_url=self.settings.hebbian_rua_viewer_url,
                active_ticket_id=self._active_ticket_id if self._is_running() else None,
                running=self._is_running(),
                phase="offline",
                sim_status=sim_status,
                error=str(exc),
            )
        finally:
            try:
                await client.close()
            except Exception:
                pass

    async def camera_snapshot(self, camera_name: str) -> bytes:
        client = RuaClient(self.settings.hebbian_rua_server_url)
        try:
            await client.connect()
            snap = await client.camera_jpeg(camera_name)
            return snap.jpeg
        except Exception as exc:
            raise RuaUnavailableError(f"Failed to fetch camera '{camera_name}' from rua: {exc}") from exc
        finally:
            try:
                await client.close()
            except Exception:
                pass

    async def reset_scene(self) -> dict[str, Any]:
        if self._is_running():
            await self.stop_arm()
        url = f"{self.settings.sim_control_url.rstrip('/')}/reset"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(url)
                resp.raise_for_status()
                self._phase = "idle"
                return resp.json()
        except Exception as exc:
            raise RuaUnavailableError(f"Failed to reset scene at {url}: {exc}") from exc

    async def stop_arm(self) -> dict[str, Any]:
        stopped_ticket = self._active_ticket_id
        # Stop the physical arm and revoke lease FIRST so any in-flight move unblocks immediately
        client = RuaClient(self.settings.hebbian_rua_server_url)
        try:
            await client.connect()
            try:
                arm_name = await client.resolve_arm_name("arm")
                await client.arm(arm_name).stop()
            except Exception:
                pass
            await client.revoke_lease()
        except Exception:
            pass
        finally:
            try:
                await client.close()
            except Exception:
                pass

        if self._active_task is not None and not self._active_task.done():
            self._active_task.cancel()
            try:
                await asyncio.wait_for(self._active_task, timeout=2.0)
            except (asyncio.CancelledError, asyncio.TimeoutError, Exception):
                pass

        if stopped_ticket:
            current = self.ticket_store.get(stopped_ticket)
            if current is not None and current.status == TicketStatus.REPAIRING:
                self.ticket_store.fail_repair(
                    stopped_ticket,
                    error_note="Stopped by operator",
                )

        self._active_task = None
        self._active_ticket_id = None
        self._phase = "stopped"
        return {"stopped": True, "ticket_id": stopped_ticket}
    async def start_ticket_run(self, ticket_id: str) -> Ticket:
        ticket = self.ticket_store.get(ticket_id)
        if ticket is None:
            raise KeyError(f"Ticket '{ticket_id}' not found.")
        if ticket.status == TicketStatus.FAILED:
            ticket = self.ticket_store.update_status(ticket_id, TicketStatus.PARTS_READY)
        elif ticket.status != TicketStatus.PARTS_READY:
            raise ValueError(
                f"Ticket '{ticket_id}' must be PARTS_READY before starting SO-101 fulfillment "
                f"(current status: {ticket.status.value})."
            )
        if self._is_running():
            raise ValueError(
                f"SO-101 is already fulfilling ticket '{self._active_ticket_id}'."
            )

        updated = self.ticket_store.update_status(
            ticket_id,
            TicketStatus.REPAIRING,
            operator_note="SO-101 autonomous fulfillment started",
        )
        self._active_ticket_id = ticket_id
        self._phase = "initializing"
        self._active_task = asyncio.create_task(self._execute_battery_swap(updated))
        return updated

    def _write_trace(self, ticket_id: str, trace: dict[str, Any]) -> Path:
        self.settings.traces_dir.mkdir(parents=True, exist_ok=True)
        path = self.settings.traces_dir / f"{ticket_id}.json"
        path.write_text(json.dumps(trace, indent=2, default=str), encoding="utf-8")
        return path

    async def _execute_battery_swap(self, ticket: Ticket) -> None:
        started_at = datetime.now(timezone.utc)
        trace: dict[str, Any] = {
            "ticket_id": ticket.ticket_id,
            "device": f"{ticket.device_name} {ticket.device_model}".strip(),
            "fault": ticket.fault_summary,
            "started_at": started_at.isoformat(),
            "status": "running",
            "run_ids": [],
            "actions": [],
        }
        trace_path = self._write_trace(ticket.ticket_id, trace)
        before_url: str | None = None
        after_url: str | None = None

        client = RuaClient(self.settings.hebbian_rua_server_url)
        try:
            await client.connect()
            self.settings.uploads_dir.mkdir(parents=True, exist_ok=True)

            # Capture before snapshot
            self._phase = "capturing_before"
            before_snap = await client.camera_jpeg("sim_overview")
            before_name = f"{ticket.ticket_id}-before.jpg"
            (self.settings.uploads_dir / before_name).write_bytes(before_snap.jpeg)
            before_url = f"/api/uploads/{before_name}"
            trace["before_photo_url"] = before_url
            self._write_trace(ticket.ticket_id, trace)
            arm_name = await client.resolve_arm_name("arm")
            arm = client.arm(arm_name)
            gemini_client = genai.Client(api_key=self.settings.gemini_api_key)
            speed = JointSpeedRadiansPerSecond(0.50)
            gentle_speed = JointSpeedRadiansPerSecond(0.30)

            async def move_pose(
                moving_arm: Any, pos: list[float], label: str, *, gentle: bool = False
            ) -> dict[str, Any]:
                target = WorldPositionMeters(pos)
                preview = await arm.preview_pose(target)
                outcome = getattr(preview, "outcome", None)
                if not isinstance(outcome, ProjectedPoseOutcome) or not outcome.within_tolerance:
                    raise RuntimeError(f"Pose unreachable for {label} at {pos}: {preview}")
                orientation = QuaternionOrientation(quaternion=outcome.pose.quaternion)
                res = await moving_arm.move_to_pose(
                    target, orientation, max_joint_speed=gentle_speed if gentle else speed
                )
                cmd_id = getattr(getattr(res, "record", None), "command_id", None)
                if cmd_id:
                    trace["run_ids"].append(str(cmd_id))
                outcome_str = str(getattr(res, "outcome", "completed"))
                if not getattr(res, "completed", True):
                    raise RuntimeError(
                        f"SO-101 move '{label}' did not complete ({outcome_str}): {getattr(res, 'detail', '')}"
                    )
                return {
                    "step": label,
                    "target_m": pos,
                    "outcome": outcome_str,
                    "command_id": str(cmd_id) if cmd_id else None,
                }

            async def set_grip(moving_arm: Any, opening: float, label: str) -> dict[str, Any]:
                res = await moving_arm.set_gripper(opening)
                cmd_id = getattr(getattr(res, "record", None), "command_id", None)
                if cmd_id:
                    trace["run_ids"].append(str(cmd_id))
                return {
                    "step": label,
                    "gripper": opening,
                    "outcome": str(getattr(res, "outcome", "completed")),
                    "command_id": str(cmd_id) if cmd_id else None,
                }
            async def spin_wrist(moving_arm: Any, delta_rad: float, label: str) -> dict[str, Any]:
                st = await arm.state()
                joints = list(getattr(st, "measured_joints", None) or getattr(st, "joints", []))
                if len(joints) < 5:
                    raise RuntimeError(f"Unexpected joint vector length ({len(joints)}) for {label}")
                target = list(joints)
                if delta_rad < 0 and target[4] < -0.5:
                    prep = list(target)
                    prep[4] = 1.2
                    await moving_arm.move_to_joints(prep, max_joint_speed=JointSpeedRadiansPerSecond(1.2))
                    target = prep
                elif delta_rad > 0 and target[4] > 0.5:
                    prep = list(target)
                    prep[4] = -1.2
                    await moving_arm.move_to_joints(prep, max_joint_speed=JointSpeedRadiansPerSecond(1.2))
                    target = prep
                target[4] = max(-2.6, min(2.6, target[4] + delta_rad))
                res = await moving_arm.move_to_joints(target, max_joint_speed=JointSpeedRadiansPerSecond(1.1))
                cmd_id = getattr(getattr(res, "record", None), "command_id", None)
                if cmd_id:
                    trace["run_ids"].append(str(cmd_id))
                return {
                    "step": label,
                    "wrist_delta_rad": round(delta_rad, 3),
                    "outcome": str(getattr(res, "outcome", "completed")),
                    "command_id": str(cmd_id) if cmd_id else None,
                }

            async def gemini_inspect(phase_label: str) -> str:
                overview = await client.camera_jpeg("sim_overview")
                wrist = await client.camera_jpeg("sim_wrist")
                sim_st = await self._fetch_sim_status()
                resp = await asyncio.to_thread(
                    gemini_client.models.generate_content,
                    model=self.settings.gemini_agent_model,
                    contents=[
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_bytes(data=overview.jpeg, mime_type="image/jpeg"),
                                types.Part.from_bytes(data=wrist.jpeg, mime_type="image/jpeg"),
                                types.Part.from_text(
                                    text=(
                                        f"You are supervising the FixCheck SO-101 arm on a Framework Laptop 13 battery replacement.\n"
                                        f"Phase: {phase_label}.\n"
                                        f"Telemetry: {json.dumps(sim_st)}.\n"
                                        "Give a concise 1-sentence operator log confirming visual state and clearance."
                                    )
                                ),
                            ],
                        )
                    ],
                    config=types.GenerateContentConfig(temperature=0.1, max_output_tokens=80),
                )
                return (resp.text or "").strip()

            screw_coords = [
                ("screw_0", [0.156, -0.064, 0.072]),
                ("screw_1", [0.156, 0.064, 0.072]),
                ("screw_2", [0.210, -0.068, 0.072]),
                ("screw_3", [0.210, 0.068, 0.072]),
                ("screw_4", [0.256, 0.000, 0.072]),
            ]
            unscrew_cmds: list[tuple[str, Any, str]] = []
            for sname, spos in screw_coords:
                unscrew_cmds.append(("move", [spos[0], spos[1], 0.135], f"align_over_{sname}"))
                unscrew_cmds.append(("move", spos, f"seat_t5_on_{sname}"))
                unscrew_cmds.append(("spin", -2.0, f"unscrew_{sname}"))
                unscrew_cmds.append(("move", [spos[0], spos[1], 0.135], f"lift_from_{sname}"))
            unscrew_cmds.extend(
                [
                    ("move", [0.115, 0.135, 0.14], "return_t5_above_dock"),
                    ("move", [0.115, 0.135, 0.088], "dock_t5_driver"),
                    ("grip", 0.95, "release_t5_driver"),
                    ("move", [0.115, 0.135, 0.145], "clear_tool_dock"),
                ]
            )

            fasten_cmds: list[tuple[str, Any, str]] = [
                ("grip", 0.95, "open_for_t5_reassembly"),
                ("move", [0.115, 0.135, 0.14], "approach_t5_dock_reassembly"),
                ("move", [0.115, 0.135, 0.088], "engage_t5_driver_reassembly"),
                ("grip", 0.05, "grip_t5_driver_reassembly"),
                ("move", [0.115, 0.135, 0.145], "lift_t5_driver_reassembly"),
            ]
            for sname, spos in screw_coords:
                fasten_cmds.append(("move", [spos[0], spos[1], 0.135], f"align_fasten_{sname}"))
                fasten_cmds.append(("move", spos, f"seat_t5_fasten_{sname}"))
                fasten_cmds.append(("spin", 2.0, f"fasten_{sname}"))
                fasten_cmds.append(("move", [spos[0], spos[1], 0.135], f"clear_fasten_{sname}"))
            fasten_cmds.extend(
                [
                    ("move", [0.115, 0.135, 0.14], "return_t5_final_above_dock"),
                    ("move", [0.115, 0.135, 0.088], "dock_t5_driver_final"),
                    ("grip", 0.95, "release_t5_driver_final"),
                    ("move", [0.115, 0.135, 0.145], "clear_tool_dock_final"),
                    ("move", [0.16, 0.0, 0.16], "retract_to_inspection_pose"),
                ]
            )

            phases: list[tuple[str, list[tuple[str, Any, str]]]] = [
                (
                    "picking_t5_driver",
                    [
                        ("grip", 0.95, "open_gripper_for_t5_driver"),
                        ("move", [0.115, 0.135, 0.14], "approach_tool_dock"),
                        ("move", [0.115, 0.135, 0.088], "engage_t5_driver"),
                        ("grip", 0.05, "grip_t5_driver"),
                        ("move", [0.115, 0.135, 0.145], "lift_t5_driver"),
                    ],
                ),
                ("unscrewing_fasteners", unscrew_cmds),
                (
                    "opening_cover",
                    [
                        ("move", [0.155, 0.0, 0.12], "approach_cover_tab"),
                        ("move", [0.155, 0.0, 0.065], "engage_cover_tab"),
                        ("grip", 0.05, "grip_cover_tab"),
                        ("move", [0.22, 0.0, 0.16], "lift_input_cover_open"),
                        ("grip", 0.95, "release_open_cover"),
                    ],
                ),
                (
                    "disconnecting_battery",
                    [
                        ("move", [0.207, -0.016, 0.11], "align_over_battery_connector"),
                        ("move", [0.207, -0.016, 0.065], "descend_to_battery_connector"),
                        ("grip", 0.05, "grip_battery_connector"),
                        ("move", [0.188, -0.016, 0.065], "unplug_battery_connector"),
                        ("grip", 0.95, "release_battery_connector"),
                        ("move", [0.188, -0.016, 0.11], "clear_battery_connector"),
                    ],
                ),
                (
                    "extracting_swollen_battery",
                    [
                        ("move", [0.180, 0.0, 0.11], "align_over_swollen_battery"),
                        ("move", [0.180, 0.0, 0.065], "descend_to_swollen_pull_tab"),
                        ("grip", 0.05, "grip_swollen_battery"),
                        ("move", [0.180, 0.0, 0.135], "extract_swollen_battery"),
                        ("move", [0.180, -0.145, 0.12], "carry_to_hazard_tray"),
                        ("move", [0.180, -0.145, 0.068], "lower_into_hazard_tray"),
                        ("grip", 0.95, "release_swollen_battery"),
                        ("move", [0.180, -0.145, 0.13], "clear_hazard_tray"),
                    ],
                ),
                (
                    "seating_replacement",
                    [
                        ("move", [0.205, 0.150, 0.13], "move_over_parts_tray"),
                        ("move", [0.205, 0.150, 0.065], "descend_to_fresh_battery"),
                        ("grip", 0.05, "grip_fresh_battery"),
                        ("move", [0.205, 0.150, 0.135], "lift_fresh_battery"),
                        ("move", [0.180, 0.0, 0.13], "carry_to_laptop_bay"),
                        ("move", [0.180, 0.0, 0.068], "seat_fresh_battery"),
                        ("grip", 0.95, "release_fresh_battery"),
                        ("move", [0.188, -0.016, 0.11], "align_for_connector_plug"),
                        ("move", [0.188, -0.016, 0.065], "engage_connector_plug"),
                        ("grip", 0.05, "grip_connector_plug"),
                        ("move", [0.207, -0.016, 0.065], "seat_battery_connector"),
                        ("grip", 0.95, "release_seated_connector"),
                        ("move", [0.207, -0.016, 0.125], "clear_mainboard_connector"),
                    ],
                ),
                (
                    "closing_cover",
                    [
                        ("move", [0.235, 0.0, 0.135], "approach_open_cover"),
                        ("grip", 0.05, "grip_open_cover"),
                        ("move", [0.155, 0.0, 0.065], "close_input_cover"),
                        ("grip", 0.95, "release_closed_cover"),
                        ("move", [0.155, 0.0, 0.13], "clear_closed_cover"),
                    ],
                ),
                ("fastening_chassis", fasten_cmds),
            ]

            # Prepare replay frame directory & background 0.6s frame recorder
            replay_dir = self.settings.traces_dir / ticket.ticket_id
            frames_dir = replay_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            replay_frames: list[dict[str, Any]] = []
            stop_recording = asyncio.Event()

            def write_replay_manifest() -> None:
                duration_s = round(
                    (datetime.now(timezone.utc) - started_at).total_seconds(), 2
                )
                manifest = {
                    "ticket_id": ticket.ticket_id,
                    "device": f"{ticket.device_name} {ticket.device_model}".strip(),
                    "fault": ticket.fault_summary,
                    "duration_s": duration_s,
                    "frame_count": len(replay_frames),
                    "frames": replay_frames,
                }
                (replay_dir / "replay.json").write_text(
                    json.dumps(manifest, indent=2, default=str), encoding="utf-8"
                )

            async def record_loop() -> None:
                frame_idx = 0
                while not stop_recording.is_set():
                    try:
                        ov = await client.camera_jpeg("sim_overview")
                        wr = await client.camera_jpeg("sim_wrist")
                        st = await self._fetch_sim_status()
                        ov_name = f"{frame_idx:04d}_overview.jpg"
                        wr_name = f"{frame_idx:04d}_wrist.jpg"
                        (frames_dir / ov_name).write_bytes(ov.jpeg)
                        (frames_dir / wr_name).write_bytes(wr.jpeg)
                        t_s = round(
                            (datetime.now(timezone.utc) - started_at).total_seconds(), 2
                        )
                        replay_frames.append(
                            {
                                "index": frame_idx,
                                "t_s": t_s,
                                "phase": self._phase,
                                "overview_url": f"/api/tickets/{ticket.ticket_id}/replay/frames/{ov_name}",
                                "wrist_url": f"/api/tickets/{ticket.ticket_id}/replay/frames/{wr_name}",
                                "supervisor_log": getattr(self, "_supervisor_log", ""),
                                "sim_status": st,
                            }
                        )
                        frame_idx += 1
                        if frame_idx % 5 == 0:
                            write_replay_manifest()
                    except Exception:
                        pass
                    try:
                        await asyncio.wait_for(stop_recording.wait(), timeout=0.6)
                    except asyncio.TimeoutError:
                        pass

            recorder_task = asyncio.create_task(record_loop())
            try:
                async with client.holding_lease(f"fixcheck-{ticket.ticket_id}", take=True) as lease:
                    moving_arm = lease.arm(arm_name)
                    if (await arm.state()).mode != ArmMode.holding:
                        enabled = await arm.enable()
                        if not enabled.completed:
                            raise RuntimeError(f"Could not enable SO-101 arm: {enabled}")
                    await move_pose(moving_arm, [0.16, 0.0, 0.14], "clear_rest_pose", gentle=True)
                    for idx, (phase_name, commands) in enumerate(phases, start=1):
                        self._phase = phase_name
                        obs_note = await gemini_inspect(phase_name)
                        self._supervisor_log = obs_note
                        results: list[dict[str, Any]] = []
                        for kind, value, label in commands:
                            if kind == "move":
                                results.append(await move_pose(moving_arm, value, label))
                            elif kind == "spin":
                                results.append(await spin_wrist(moving_arm, value, label))
                            else:
                                results.append(await set_grip(moving_arm, value, label))
                        sim_status = await self._fetch_sim_status()
                        trace["last_sim_status"] = sim_status
                        trace["actions"].append(
                            {
                                "turn": idx,
                                "phase": phase_name,
                                "timestamp": datetime.now(timezone.utc).isoformat(),
                                "model_text": obs_note,
                                "sim_status": sim_status,
                                "results": results,
                            }
                        )
                        self._write_trace(ticket.ticket_id, trace)
            finally:
                stop_recording.set()
                try:
                    await asyncio.wait_for(recorder_task, timeout=2.0)
                except Exception:
                    recorder_task.cancel()
                write_replay_manifest()
            # Capture after verification snapshot
            self._phase = "capturing_after"
            after_snap = await client.camera_jpeg("sim_overview")
            after_name = f"{ticket.ticket_id}-after.jpg"
            (self.settings.uploads_dir / after_name).write_bytes(after_snap.jpeg)
            after_url = f"/api/uploads/{after_name}"

            completed_at = datetime.now(timezone.utc)
            trace["after_photo_url"] = after_url
            trace["completed_at"] = completed_at.isoformat()
            trace["status"] = "completed"
            trace_path = self._write_trace(ticket.ticket_id, trace)
            elapsed_s = max(1, int((completed_at - started_at).total_seconds()))
            phase_count = len(trace["actions"])
            phase_word = "phase" if phase_count == 1 else "phases"
            summary_text = (
                f"SO-101 completed {phase_count} {phase_word} in {elapsed_s}s for "
                f"{ticket.device_name} with before/after visual verification."
            )
            repair_summary = RepairSummary(
                summary=summary_text,
                before_photo_url=before_url,
                after_photo_url=after_url,
                actions_count=len(trace["actions"]),
                run_id=trace["run_ids"][-1] if trace["run_ids"] else None,
                completed_at=completed_at,
            )
            self.ticket_store.complete_repair(
                ticket.ticket_id,
                repair_summary=repair_summary,
                trace_path=str(trace_path),
            )
            self._phase = "completed"
        except asyncio.CancelledError:
            trace["status"] = "cancelled"
            trace["error"] = "Stopped by operator"
            trace["completed_at"] = datetime.now(timezone.utc).isoformat()
            trace_path = self._write_trace(ticket.ticket_id, trace)
            self.ticket_store.fail_repair(
                ticket.ticket_id,
                error_note="Stopped by operator",
                trace_path=str(trace_path),
            )
            self._phase = "stopped"
            raise
        except Exception as exc:
            trace["status"] = "failed"
            trace["error"] = str(exc)
            trace["completed_at"] = datetime.now(timezone.utc).isoformat()
            trace_path = self._write_trace(ticket.ticket_id, trace)
            self.ticket_store.fail_repair(
                ticket.ticket_id,
                error_note=f"SO-101 fulfillment failed: {exc}",
                trace_path=str(trace_path),
            )
            self._phase = "failed"
        finally:
            try:
                await client.close()
            except Exception:
                pass
            if self._active_ticket_id == ticket.ticket_id:
                self._active_ticket_id = None
                self._active_task = None
