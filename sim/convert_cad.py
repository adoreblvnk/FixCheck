"""Export Framework Laptop 13 base, input cover (no logo), and battery from STEP to OBJ.

Run with FreeCAD:
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd sim/convert_cad.py
"""
from pathlib import Path
import FreeCAD
import Import
import Mesh
import MeshPart

OUT_DIR = Path("sim/assets/raw")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def export_shapes_to_obj(shapes, out_path: Path, linear_deflection: float = 0.6) -> None:
    combined = Mesh.Mesh()
    for shape in shapes:
        mesh = MeshPart.meshFromShape(
            Shape=shape,
            LinearDeflection=linear_deflection,
            AngularDeflection=0.45,
            Relative=False,
        )
        combined.addMesh(mesh)
    combined.write(str(out_path))
    print(f"Exported {out_path} ({combined.CountFacets} faces)")


def main() -> None:
    doc = FreeCAD.newDocument("fw13")
    Import.insert("third_party/Framework-Laptop-13/Framework Laptop 13 CAD.stp", "fw13")

    base_shapes = []
    cover_shapes = []

    for obj in doc.Objects:
        if not hasattr(obj, "Shape") or not obj.Shape.Solids:
            continue
        label = obj.Label.upper()
        # Drop logo and top LCD assembly so the open laptop base + hinged input cover are clean.
        if "LOGO" in label or "LCD" in label or "COVER_A" in label or "BEZEL" in label or "ALL_ASM" in label or "MAIN_ASM" in label or "LOG_ASM" in label:
            continue
        if "D_COVER_REFER_2" in label or "D_COVER_REFER_3" in label or "D_COVER_REFER_4" in label or "FRAME_REFER_1" in label:
            base_shapes.append(obj.Shape)
        elif "C_COVER_REFER_2" in label or "C_COVER_REFER_3" in label or "C_COVER_REFER_4" in label:
            cover_shapes.append(obj.Shape)

    if not base_shapes or not cover_shapes:
        raise RuntimeError(f"Expected base ({len(base_shapes)}) and cover ({len(cover_shapes)}) shapes")

    export_shapes_to_obj(base_shapes, OUT_DIR / "fw13_base_raw.obj", linear_deflection=0.8)
    export_shapes_to_obj(cover_shapes, OUT_DIR / "fw13_input_cover_raw.obj", linear_deflection=0.8)

    bdoc = FreeCAD.newDocument("fw13_bat")
    Import.insert("third_party/Framework-Laptop-13/Battery/FWKNAQ9_G01_20210911.stp", "fw13_bat")
    bat_shapes = [
        obj.Shape
        for obj in bdoc.Objects
        if hasattr(obj, "Shape") and obj.Shape.Solids and obj.TypeId == "Part::Feature"
    ]
    export_shapes_to_obj(bat_shapes, OUT_DIR / "fw13_battery_raw.obj", linear_deflection=0.8)


main()
