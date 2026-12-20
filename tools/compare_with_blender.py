"""Compares how a character stands in the viewer with the same model as Blender reads it, bone by bone.

    python tools/compare_with_blender.py CHARACTER MODEL.fbx BLENDER.exe

CHARACTER is the name of a file in assets/characters, without its ending. MODEL.fbx is the same figure taken out of the game by another
program (AnimeStudio exports it), so that the two have nothing in common but the game. It says by how much the bones lie apart and
by how much the box round all that is shown differs, and fails if either is more than a millimetre.
"""

import json
import math
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOST = 0.001  # metres

# Run by Blender. It has z up and whoever it shows faces -y; the viewer has y up, and they face +z. Blender's axes are right-handed.
# The exporter writes centimetres and calls them metres, by a scale of 0.01 on top of a model that is 1 unit to the metre.
IN_BLENDER = """
import bpy, json, sys
model, shown, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.wm.fbx_import(filepath=model)
def place(v):
    return [-v.x * 100, v.z * 100, -v.y * 100]
bones, corners = {}, []
for thing in bpy.context.scene.objects:
    if thing.type == "ARMATURE":
        bones[thing.name] = place(thing.matrix_world.translation)
        for bone in thing.pose.bones:
            bones[bone.name] = place(thing.matrix_world @ bone.head)
    elif thing.type == "EMPTY":
        bones.setdefault(thing.name, place(thing.matrix_world.translation))
    elif thing.type == "MESH" and thing.name in json.loads(shown):
        seen = thing.evaluated_get(bpy.context.evaluated_depsgraph_get())
        corners += [place(seen.matrix_world @ v.co) for v in seen.to_mesh().vertices]
box = [[f(c[i] for c in corners) for i in range(3)] for f in (min, max)]
json.dump({"bones": bones, "box": box}, open(out, "w"))
"""


def in_viewer(character, folder):
    (folder / "script.txt").write_text("report report.txt\n")
    subprocess.run([ROOT / "build" / "sunna_viewer.exe", "--script", "script.txt", "--processor", "--character", character],
                   cwd=folder, check=True)
    lines = (folder / "report.txt").read_text(encoding="utf-8").splitlines()
    report = [line.split(": ", 1) for line in lines]
    if ["game data", "found"] not in report:
        sys.exit(f"The viewer cannot show {character}: {dict(report).get('told')}")
    bones = {name[5:]: [float(x) for x in value.split()] for name, value in report if name.startswith("bone ")}
    box = [[float(x) for x in corner.split()] for corner in dict(report)["fills"].split(" to ")]
    return bones, box, dict(report)["shown parts"].split(", ")


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    character, model, blender = sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="sunna compare ") as name:
        folder = pathlib.Path(name)
        bones, box, shown = in_viewer(character, folder)
        (folder / "read.py").write_text(IN_BLENDER, encoding="utf-8")
        said = subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", folder / "read.py", "--",
                               model, json.dumps(shown), folder / "blender.json"], capture_output=True, text=True, errors="replace")
        if said.returncode:
            sys.exit(f"Blender could not read {model}:\n{said.stdout[-2000:]}{said.stderr[-2000:]}")
        theirs = json.loads((folder / "blender.json").read_text())

    both = sorted(bones.keys() & theirs["bones"].keys())
    apart = sorted(((math.dist(bones[bone], theirs["bones"][bone]), bone) for bone in both), reverse=True)
    if not apart:
        sys.exit("The two have no bone in common.")
    print(f"{len(both)} of {len(bones)} bones are in both. Furthest apart:")
    for distance, bone in apart[:5]:
        print(f"  {distance * 1000:8.3f} mm  {bone}")
    missing = sorted(bones.keys() - theirs["bones"].keys())
    if missing:
        print(f"Only in the viewer: {', '.join(missing)}")
    differ = max(abs(a - b) for ours, other in zip(box, theirs["box"]) for a, b in zip(ours, other))
    print(f"The box round all that is shown: {box} here, {[[round(x, 4) for x in c] for c in theirs['box']]} in Blender")
    print(f"  {differ * 1000:8.3f} mm  at most")
    return 1 if apart[0][0] > MOST or differ > MOST or missing else 0


if __name__ == "__main__":
    sys.exit(main())
