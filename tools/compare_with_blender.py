"""Compares how a character is in the viewer with the same clips on the same model as Blender plays them, bone by bone.

    python tools/compare_with_blender.py CHARACTER[.OUTFIT] MODEL.fbx BLENDER.exe CLIP.anim[+OVER.anim]...

CHARACTER is the name of a file in assets/characters, without its ending, and so is CHARACTER.OUTFIT; CHARACTER.cat is their cat, which is in assets/cats,
and is compared as seen from the bone that all of it hangs from, as its clips take it somewhere. MODEL.fbx is the same figure and each CLIP.anim one of its
clips, under the game's name for it: one that stays in its place, as the viewer takes the way out of those that go somewhere. Both are taken out of the game by another program (AnimeStudio exports them), so that the two have
little in common but the game. OVER.anim is an outfit's own clip, which the game lays over the other for what only that outfit has. At moments throughout each clip, most of them between two of its frames, it says by how much the bones
lie apart, by how much the box round each part differs, and by how much the shapes of the face do. It fails if a bone or a box is more
than a millimetre off, or a shape more than a hundredth.

What a clip leaves still swings in the viewer, and not in Blender: a bone that hangs from one that swings is left out, and named. So is, in the box round a
part, what hangs on any that swings: the rest of the part is compared. It says how many parts are compared whole, how many so, and which not at all, as
all of them swings. It fails if there is no part to compare.

An exported part can have its list of bones in another order than its corners mean, if the game holds two versions of it: Sunbringer's cape is so. Where a
bone was as the part was hung on it is not where it stands in the model then. Such a part is hung on those that do stand there, by the model alone, and named.
"""

import json
import math
import pathlib
import struct
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
MOST, MOST_OF_A_SHAPE = 0.001, 0.01  # metres, and of the whole of a shape
MOMENTS = 24

# Run by Blender. It has z up and whoever it shows faces -y; the viewer has y up, and they face +z. Blender's axes are right-handed.
# The exporter writes centimetres and calls them metres, by a scale of 0.01 on top of a model that is 1 unit to the metre. It mirrors x.
IN_BLENDER = r"""
import bpy, json, math, pathlib, re, sys, zlib
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector
model, asked, out = sys.argv[sys.argv.index("--") + 1:]
asked = json.loads(pathlib.Path(asked).read_text())

def read(path):
    '''What each path is moved by: {"Rotation" and so on or a shape: [[second, numbers...]...]}'''
    tracks, keys, kind, shape = {}, [], None, None
    for line in open(path, encoding="utf-8"):
        if line.startswith("  m_"):
            kind = re.match(r"  m_(Rotation|Position|Scale|Float)Curves:", line)
            kind = kind and kind[1]
        elif not kind:
            continue
        elif line.startswith("        time: "):
            keys.append([float(line[14:])])
        elif line.startswith("        value: "):
            keys[-1] += [float(x) for x in re.findall(r"-?\d[-+.\deE]*", line[15:])]
        elif line.startswith("    attribute: "):
            shape = line[15:].strip()
        elif line.startswith("    path:"):
            path_of = line[9:].strip()
            moved = int(path_of[5:]) if path_of.startswith("path_") else zlib.crc32(path_of.encode())
            tracks.setdefault(moved, {})[shape if kind == "Float" else kind] = keys
            keys = []
    return tracks

def put(bag, data_path, index, frames, values):
    curve = bag.fcurves.new(data_path, index=index)
    if max(values) == min(values):
        frames, values = frames[:1], values[:1]
    curve.keyframe_points.add(len(frames))
    curve.keyframe_points.foreach_set("co", [x for pair in zip(frames, values) for x in pair])
    curve.keyframe_points.foreach_set("interpolation", [1] * len(frames))  # straight from one to the next
    curve.update()

def bag_for(thing, name):
    action = bpy.data.actions.new(name)
    slot = action.slots.new(id_type=thing.id_type, name=name)
    bag = action.layers.new("all").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    data = thing.animation_data_create()
    data.action, data.action_slot = action, slot
    return bag

def play(armature, tracks, rate):
    '''Keys the clip onto the model; gives how many of what it moves were found.'''
    found, bags = set(), {armature: bag_for(armature, "bones")}
    above, at = [], armature  # she has her bones right below the whole of her; the cat has another in between, and in Blender that is a thing of its own, as the armature is
    while at.parent:
        above, at = [at] + above, at.parent
    for n, bone in [*enumerate(above, 1)] + [(0, bone) for bone in armature.data.bones]:
        path, at = [], None if n else bone
        while at:
            path, at = [at.name] + path, at.parent
        moved = zlib.crc32("/".join([thing.name for thing in (above[:n] if n else above)] + path).encode())
        if moved not in tracks:
            continue
        found.add(moved)
        if n:
            back, posed, start = Matrix(), bone, ""
            bag = bags.setdefault(bone, None) or bag_for(bone, bone.name)
            bags[bone] = bag
        else:
            back = (bone.parent.matrix_local.inverted() @ bone.matrix_local if bone.parent else bone.matrix_local).inverted()
            posed, start, bag = armature.pose.bones[bone.name], f'pose.bones["{bone.name}"].', bags[armature]
        rows, last = [], None
        keys = tracks[moved]
        for (_, x, y, z), (_, i, j, k, w), (_, a, b, c) in zip(keys["Position"], keys["Rotation"], keys["Scale"], strict=True):
            there = Matrix.LocRotScale(Vector((-x, y, z)), Quaternion((w, i, -j, -k)), Vector((a, b, c)))
            place, turn, size = (back @ there).decompose()
            if last and last.dot(turn) < 0:
                turn.negate()
            last = turn
            rows.append([*place, *turn, *size])
        frames = [key[0] * rate for key in keys["Position"]]
        posed.rotation_mode = "QUATERNION"
        for n, (what, index) in enumerate([("location", i) for i in range(3)] + [("rotation_quaternion", i) for i in range(4)] +
                                          [("scale", i) for i in range(3)]):
            put(bag, start + what, index, frames, [row[n] for row in rows])
    for thing in bpy.context.scene.objects:
        if thing.type != "MESH" or not thing.data.shape_keys:
            continue
        keys = tracks.get(zlib.crc32(thing.name.encode()), {})
        bag = bag_for(thing.data.shape_keys, thing.name)
        for shape in thing.data.shape_keys.key_blocks[1:]:
            moved = keys.get(f"blendShape.{zlib.crc32(shape.name.encode())}")
            if moved:
                put(bag, f'key_blocks["{shape.name}"].value', 0, [k[0] * rate for k in moved], [k[1] / 100 for k in moved])
    return len(found)

def hang_right(armature, part):
    '''For a part that names other bones than those that stand where its own were as it was hung on them: which one each of its groups means, and what
    takes a corner from the model to that bone. Nothing if it names the right ones, or if for one of them none stands there: then that is how it is made.'''
    def apart(a, b):
        return max(abs(x - y) for row, other in zip(a, b) for x, y in zip(row, other))
    means, wrong = {}, False
    for group in part.vertex_groups:
        was, bones = armature.data.bones[group.name].matrix_local, armature.pose.bones
        name = group.name if apart(was, bones[group.name].matrix) < 1e-3 else min(bones, key=lambda bone: apart(was, bone.matrix)).name
        if apart(was, bones[name].matrix) > 1e-3:
            return {}
        means[group.index] = name, was.inverted() @ armature.matrix_world.inverted() @ part.matrix_world
        wrong = wrong or name != group.name
    return means if wrong else {}

def corners_of(part, seen, armature, means):
    if not means:
        return [seen.matrix_world @ v.co for v in seen.to_mesh().vertices]
    moves = {index: armature.matrix_world @ armature.pose.bones[name].matrix @ to_bone for index, (name, to_bone) in means.items()}
    return [sum((moves[g.group] @ v.co * g.weight for g in v.groups), Vector()) / sum(g.weight for g in v.groups) for v in part.data.vertices]

def place(v):
    return [-v.x * 100, v.z * 100, -v.y * 100]

told = []
for clip in asked["clips"]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=model)
    scene = bpy.context.scene
    armature = next(thing for thing in scene.objects if thing.type == "ARMATURE")
    hung = {thing.name: hang_right(armature, thing) for thing in scene.objects if thing.type == "MESH" and thing.name in asked["shown"]}
    tracks = {}
    for file in clip["files"]:
        tracks.update(read(file))
    moved = sum("Position" in keys for keys in tracks.values())
    bones_moved = play(armature, tracks, clip["rate"])
    for seconds in clip["moments"]:
        frame = math.floor(seconds * clip["rate"])
        scene.frame_set(frame, subframe=seconds * clip["rate"] - frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        now = {"bones": {}, "boxes": {}, "still": {}, "shapes": {}, "whole": [], "above": {}, "found": f"{bones_moved} of {moved}", "hung": [part for part in hung if hung[part]]}
        swings = {bone.name for bone in armature.data.bones if {bone.name, *(above.name for above in bone.parent_recursive)} & set(clip["swings"])}
        for thing in scene.objects:
            seen = thing.evaluated_get(depsgraph)
            if thing.type == "MESH" and thing.data.shape_keys:
                for shape in seen.data.shape_keys.key_blocks[1:] if seen.data.shape_keys else thing.data.shape_keys.key_blocks[1:]:
                    now["shapes"][f"{thing.name} {shape.name}"] = min(max(shape.value, 0), 1)
            if thing.type == "ARMATURE":
                now["bones"][thing.name] = place(seen.matrix_world.translation)
                for bone in seen.pose.bones:
                    now["bones"][bone.name] = place(seen.matrix_world @ bone.head)
                    now["above"][bone.name] = [above.name for above in bone.parent_recursive]
            elif thing.type == "EMPTY":
                now["bones"].setdefault(thing.name, place(seen.matrix_world.translation))
            elif thing.type == "MESH" and thing.name in asked["shown"]:
                means = hung[thing.name]
                corners = [place(at) for at in corners_of(thing, seen, armature.evaluated_get(depsgraph), means)]
                now["boxes"][thing.name] = [f(c[i] for c in corners) for f in (min, max) for i in range(3)]
                swinging = {group.index for group in thing.vertex_groups if (means[group.index][0] if means else group.name) in swings}
                still = [c for c, v in zip(corners, thing.data.vertices, strict=True) if not any(g.group in swinging and g.weight > 0 for g in v.groups)]
                if len(still) == len(corners):
                    now["whole"].append(thing.name)
                if still:
                    now["still"][thing.name] = [f(c[i] for c in still) for f in (min, max) for i in range(3)]
        told.append(now)
json.dump(told, open(out, "w"))
"""


def report_of(path):
    return dict(line.split(": ", 1) for line in path.read_text(encoding="utf-8").splitlines())


def cat_alone(character, folder):
    """Lays the character's file that lies in the cat's (src/cat_file.h) where the viewer finds it as somebody of their own."""
    file = (ROOT / "assets" / "cats" / f"{character}.cat").read_bytes()
    calls, leaves = struct.unpack_from("<2I", file, 20)
    (folder / "characters").mkdir()
    (folder / "characters" / "cat.character").write_bytes(file[32 + 160 * calls + 16 * leaves:])


def run_viewer(character, folder, script):
    character, _, outfit = character.partition(".")
    if outfit == "cat":
        character, outfit = "cat", ""
        assets = folder
    else:
        assets = ROOT / "assets"
    (folder / "script.txt").write_text(script)
    (folder / "choices.txt").write_text(f"outfit of {character}: {outfit.replace('-', ' ') or 'Default'}\n")
    subprocess.run([ROOT / "build" / "sunna_viewer.exe", "--script", "script.txt", "--processor", "--character", character, "--assets", assets, "--choices", "choices.txt"],
                   cwd=folder, check=True)


def in_viewer(character, files, folder):
    """The clips, with the moments they are looked at, and how she is at each."""
    clips, reports = [], []
    for name, those in files.items():
        pick = f"press L\ntype {name}\npress Enter\n"
        run_viewer(character, folder, f"{pick}report begin.txt\n")
        report = report_of(folder / "begin.txt")
        if report["game data"] != "found":
            sys.exit(f"The viewer cannot show {character}: {report.get('told')}")
        if "card" in report:
            sys.exit(f"The viewer says: {report['card']}")
        if report.get("clip") != name:
            sys.exit(f"The viewer does not play {name}.")
        passage = report.get("passing into it", "0 of 0 s").split()[2]
        length = float(report["moment"].split()[2])
        moments = [round(length * i / MOMENTS, 4) for i in range(MOMENTS)]
        clips.append({"name": name, "files": [str(file.resolve()) for file in those], "rate": 60, "moments": moments, "swings": [bone for bone in report["swings"].split(", ") if bone]})
        waits = "".join(f"wait {moment - before:.4f}\nreport {moment}.txt\n" for before, moment in zip([0, *moments], moments))
        run_viewer(character, folder, f"{pick}wait {passage}\n{waits}")
        reports += [report_of(folder / f"{moment}.txt") for moment in moments]
    return clips, reports


def numbers(text):
    return [float(x) for x in text.replace(" to ", " ").split()]


def swung(ours, theirs):
    """The bones that the viewer has elsewhere than the clip, as one that they hang from swings."""
    swings = set(ours["swings"].split(", "))
    return {bone for bone, above in theirs["above"].items() if swings & set(above)}


def boxes_of(ours, start):
    return {name[len(start):-6]: numbers(value) for name, value in ours.items() if name.startswith(start) and name.endswith(" fills")}


def compare(ours, theirs, goes):
    """The most by which each kind of thing differs, and what it is that does: bones, boxes round what does not swing of the parts, and shapes. Of who goes somewhere in
    their clips all is seen from the bone that the others hang from."""
    if goes:
        first = next(name[5:] for name in ours if name.startswith("bone "))
        way = [b - a for a, b in zip(numbers(ours[f"bone {first}"]), theirs["bones"][first])]
        theirs = {**theirs, "bones": {name: [x - by for x, by in zip(at, way)] for name, at in theirs["bones"].items()},
                  **{kind: {name: [x - by for x, by in zip(box, way * 2)] for name, box in theirs[kind].items()} for kind in ("boxes", "still")}}
    left_out = swung(ours, theirs)
    bones = {name[5:]: numbers(value) for name, value in ours.items() if name.startswith("bone ")}
    boxes, still = boxes_of(ours, "part "), boxes_of(ours, "still of ")
    shapes = {name[6:]: float(value) for name, value in ours.items() if name.startswith("shape ")}
    missing = (bones.keys() - theirs["bones"].keys()) | (boxes.keys() - theirs["boxes"].keys()) | (shapes.keys() - theirs["shapes"].keys())
    if missing or not bones or not boxes:
        sys.exit(f"Blender's model lacks {', '.join(sorted(missing)) or 'everything'}.")
    theirs = {**theirs, **{kind: {name: box for name, box in theirs[kind].items() if name in boxes} for kind in ("boxes", "still")}}  # what is put away in that clip is not seen
    if still.keys() != theirs["still"].keys():
        sys.exit(f"Only one of the two has something that does not swing of {', '.join(sorted(still.keys() ^ theirs['still'].keys()))}.")
    return (max((math.dist(at, theirs["bones"][name]), name) for name, at in bones.items() if name not in left_out),
            max(((max(abs(a - b) for a, b in zip(box, theirs["still"][name], strict=True)), name) for name, box in still.items()), default=(0, "none")),
            max(((abs(share - theirs["shapes"][name]), name) for name, share in shapes.items()), default=(0, "none")))


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    character, model, blender = sys.argv[1:4]
    files = {pathlib.Path(given.split("+")[0]).stem: [pathlib.Path(path) for path in given.split("+")] for given in sys.argv[4:]}
    with tempfile.TemporaryDirectory(prefix="sunna compare ") as name:
        folder = pathlib.Path(name)
        if character.endswith(".cat"):
            cat_alone(character[:-4], folder)
        clips, reports = in_viewer(character, files, folder)
        (folder / "asked.json").write_text(json.dumps({"clips": clips, "shown": sorted({part for report in reports for part in report["shown parts"].split(", ")})}))
        (folder / "read.py").write_text(IN_BLENDER, encoding="utf-8")
        said = subprocess.run([blender, "-b", "--factory-startup", "--python-exit-code", "1", "--python", folder / "read.py", "--",
                               model, folder / "asked.json", folder / "blender.json"], capture_output=True, text=True, errors="replace")
        if said.returncode:
            sys.exit(f"Blender could not play them:\n{said.stdout[-2000:]}{said.stderr[-2000:]}")
        theirs = json.loads((folder / "blender.json").read_text())

    good = True
    for clip in clips:
        mine, reports = reports[:len(clip["moments"])], reports[len(clip["moments"]):]
        other, theirs = theirs[:len(mine)], theirs[len(mine):]
        worst = [max(kind) for kind in zip(*(compare(*both, character.endswith(".cat")) for both in zip(mine, other, strict=True)))]
        (bone, of_bone), (box, of_box), (shape, of_shape) = worst
        parts, still, whole = other[0]["boxes"], other[0]["still"], other[0]["whole"]
        good = good and still and bone <= MOST and box <= MOST and shape <= MOST_OF_A_SHAPE
        print(f"{clip['name']}, at {len(mine)} moments. Blender's model has {other[0]['found']} things it moves. At most apart:")
        print(f"  {bone * 1000:8.3f} mm  bone {of_bone}")
        print(f"  {box * 1000:8.3f} mm  box round {of_box}")
        print(f"  {shape * 100:8.3f} %   shape {of_shape}")
        print(f"  compared: {len(whole)} of {len(parts)} parts whole, {len(still) - len(whole)} but for what swings of them")
        if other[0]["hung"]:
            print(f"  hung on other bones than the model names, as those stood where it was hung: {', '.join(other[0]['hung'])}")
        if not_at_all := sorted(parts.keys() - still.keys()):
            print(f"  not compared, as all of them swings: {', '.join(not_at_all)}")
        if left_out := sorted(swung(mine[0], other[0])):
            print(f"  left out, as they swing: {', '.join(left_out)}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
