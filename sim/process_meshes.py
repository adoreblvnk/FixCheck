"""Normalize FreeCAD OBJ exports to MuJoCo Z-up meters, simplify, and generate CoACD collisions.

Run with:
  .venv/bin/python sim/process_meshes.py
"""
from pathlib import Path
import coacd
import numpy as np
import trimesh

RAW_DIR = Path("sim/assets/raw")
OUT_DIR = Path("sim/assets")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Scale Framework Laptop 13 (298 x 230 mm) to ~160 x 124 mm so the full laptop,
# hazard disposal tray, and fresh battery tray sit comfortably inside SO-101 reach.
SCALE = 0.00054  # mm -> meters * 0.54

# STEP reference origin: X=0 (centered), Y=-13.4 (bottom of D-cover), Z=115.0 (mid-depth)
STEP_Y_MIN = -13.4
STEP_Z_MID = 115.0


def step_to_mujoco_vertices(verts: np.ndarray) -> np.ndarray:
    """Map FreeCAD STEP (X=width, Y=up, Z=depth from rear hinge) to MuJoCo (X=forward, Y=left, Z=up).

    Rear hinge (Z_step=0) maps to +X (away from arm), front battery edge (Z_step=230) maps to -X (toward arm).
    """
    out = np.empty_like(verts)
    out[:, 0] = -(verts[:, 2] - STEP_Z_MID) * SCALE
    out[:, 1] = verts[:, 0] * SCALE
    out[:, 2] = (verts[:, 1] - STEP_Y_MIN) * SCALE
    return out


def process_part(
    raw_name: str,
    out_name: str,
    *,
    local_origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    swell_z_scale: float = 1.0,
    run_coacd: bool = False,
    max_convex_hull: int = 8,
) -> dict:
    mesh = trimesh.load(RAW_DIR / raw_name, force="mesh")
    mesh.vertices = step_to_mujoco_vertices(mesh.vertices)
    origin = np.array(local_origin, dtype=float)
    mesh.vertices = mesh.vertices - origin
    if swell_z_scale != 1.0:
        # Subtle upward bulge in the center of the swollen Li-ion battery pack
        verts = np.asarray(mesh.vertices, dtype=float)
        z_min = float(verts[:, 2].min())
        x_span = max(float(np.ptp(verts[:, 0])), 1e-6)
        y_span = max(float(np.ptp(verts[:, 1])), 1e-6)
        nx = (verts[:, 0] - verts[:, 0].mean()) / (0.5 * x_span)
        ny = (verts[:, 1] - verts[:, 1].mean()) / (0.5 * y_span)
        bulge = np.clip(1.0 - 0.65 * (nx**2 + ny**2), 0.0, 1.0)
        verts[:, 2] = z_min + (verts[:, 2] - z_min) * (1.0 + (swell_z_scale - 1.0) * bulge)
        mesh.vertices = verts
    out_path = OUT_DIR / f"{out_name}.obj"
    mesh.export(out_path)
    bounds = mesh.bounds
    size = bounds[1] - bounds[0]
    info = {
        "file": str(out_path),
        "faces": len(mesh.faces),
        "bounds_min": bounds[0].round(4).tolist(),
        "bounds_max": bounds[1].round(4).tolist(),
        "size": size.round(4).tolist(),
    }

    if run_coacd:
        coacd_mesh = coacd.Mesh(mesh.vertices, mesh.faces)
        parts = coacd.run_coacd(coacd_mesh, threshold=0.08, max_convex_hull=max_convex_hull)
        col_files = []
        for idx, (vs, fs) in enumerate(parts):
            c_mesh = trimesh.Trimesh(vertices=vs, faces=fs)
            c_path = OUT_DIR / f"{out_name}_col_{idx}.obj"
            c_mesh.export(c_path)
            col_files.append(c_path.name)
        info["collision_parts"] = col_files

    print(f"{out_name}: faces={info['faces']} size={info['size']} bounds={info['bounds_min']}..{info['bounds_max']}")
    return info


def main() -> None:
    # Base centered at laptop origin (0, 0, 0)
    base_info = process_part("fw13_base_raw.obj", "fw13_base", run_coacd=True, max_convex_hull=8)

    # Input cover pivoted around its rear hinge edge (+X max of laptop)
    hinge_x = base_info["bounds_max"][0]
    hinge_z = base_info["bounds_max"][2]
    print(f"Input cover hinge pivot: x={hinge_x:.4f}, z={hinge_z:.4f}")
    process_part(
        "fw13_input_cover_raw.obj",
        "fw13_input_cover",
        local_origin=(hinge_x, 0.0, hinge_z),
    )
    # Fit battery cleanly to real Framework 13 battery bay dimensions (100mm x 240mm x 7.6mm scaled)
    bat_raw = trimesh.load(RAW_DIR / "fw13_battery_raw.obj", force="mesh")
    bat_verts = step_to_mujoco_vertices(np.asarray(bat_raw.vertices, dtype=float))
    bat_center = 0.5 * (bat_verts.min(axis=0) + bat_verts.max(axis=0))
    bat_size = bat_verts.max(axis=0) - bat_verts.min(axis=0)
    target_size = np.array([0.054, 0.128, 0.0046], dtype=float)
    fit_scale = target_size / np.maximum(bat_size, 1e-6)
    print(f"Battery raw size={bat_size.round(4).tolist()} -> fit_scale={fit_scale.round(3).tolist()}")

    for out_name, swell in (("fw13_battery_fresh", 1.0), ("fw13_battery_swollen", 2.3)):
        m = trimesh.load(RAW_DIR / "fw13_battery_raw.obj", force="mesh")
        v = (step_to_mujoco_vertices(np.asarray(m.vertices, dtype=float)) - bat_center) * fit_scale
        if swell != 1.0:
            z_min = float(v[:, 2].min())
            x_span = max(float(np.ptp(v[:, 0])), 1e-6)
            y_span = max(float(np.ptp(v[:, 1])), 1e-6)
            nx = (v[:, 0] - v[:, 0].mean()) / (0.5 * x_span)
            ny = (v[:, 1] - v[:, 1].mean()) / (0.5 * y_span)
            bulge = np.clip(1.0 - 0.65 * (nx**2 + ny**2), 0.0, 1.0)
            v[:, 2] = z_min + (v[:, 2] - z_min) * (1.0 + (swell - 1.0) * bulge)
        m.vertices = v
        out_path = OUT_DIR / f"{out_name}.obj"
        m.export(out_path)
        b = m.bounds
        print(f"{out_name}: faces={len(m.faces)} size={(b[1]-b[0]).round(4).tolist()}")
if __name__ == "__main__":
    main()
