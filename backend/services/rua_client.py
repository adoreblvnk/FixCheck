from typing import List
import httpx
from backend.config import Settings
from backend.schemas import RuaStatusResponse, SO101PoseStep

SO101_RECOVERY_TRAJECTORY: List[SO101PoseStep] = [
    SO101PoseStep(
        phase="HOME_POSE",
        description="Calibrating 6-DOF SO-101 joints at safe home pose",
        joints_deg=[0.0, 15.0, 55.0, 35.0, 0.0, 15.0],
    ),
    SO101PoseStep(
        phase="ALIGN_JIG",
        description="Positioning end-effector above router reset pin",
        joints_deg=[-5.0, 42.0, 72.0, 56.0, 0.0, 12.0],
    ),
    SO101PoseStep(
        phase="ENGAGE_PIN",
        description="Depressing hardware reset pin on router PCB (3.2s hold)",
        joints_deg=[-5.0, 56.0, 73.0, 46.0, 0.0, 2.0],
    ),
    SO101PoseStep(
        phase="POWER_CYCLE",
        description="Toggling 12V DC power switch on router",
        joints_deg=[7.0, 58.0, 70.0, 47.0, 18.0, 2.0],
    ),
    SO101PoseStep(
        phase="VERIFY_LED",
        description="Retracting to inspection pose & polling WAN/SYS LED",
        joints_deg=[0.0, 26.0, 62.0, 42.0, 0.0, 15.0],
    ),
    SO101PoseStep(
        phase="RELEASE",
        description="Returning SO-101 arm to park pose (recovery verified)",
        joints_deg=[0.0, 15.0, 55.0, 35.0, 0.0, 15.0],
    ),
]


async def get_rua_status(settings: Settings) -> RuaStatusResponse:
    base_url = settings.hebbian_rua_server_url.rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{base_url}/state")
            resp.raise_for_status()
            data = resp.json()
            joints = data.get("measured_joints", [])
            if not isinstance(joints, list):
                joints = []
            return RuaStatusResponse(
                connected=True,
                mode="LIVE_RUA",
                server_url=settings.hebbian_rua_server_url,
                viewer_url=settings.hebbian_rua_viewer_url,
                measured_joints=[float(j) for j in joints[:6]],
            )
    except Exception:
        return RuaStatusResponse(
            connected=False,
            mode="SIMULATED_SO101",
            server_url=settings.hebbian_rua_server_url,
            viewer_url=settings.hebbian_rua_viewer_url,
            measured_joints=[0.0, -25.0, 45.0, -20.0, 0.0, 15.0],
        )


def get_recovery_trajectory() -> List[SO101PoseStep]:
    return SO101_RECOVERY_TRAJECTORY
