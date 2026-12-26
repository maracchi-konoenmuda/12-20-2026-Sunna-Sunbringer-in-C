"""A page on which joints are set by hand on the pictures of a video, for tools/poses.py to read.

    python tools/mark_joints.py BEATS MARKS.json [VIDEO]
    python tools/mark_joints.py build/rehearsal-video/beats "the marks.json" build/rehearsal-video/rehearsal.mp4

BEATS is the folder that tools/studio_camera.py wrote: the picture of each beat, lined up on the wall, and its cameras. What is set is written into MARKS.json at once (tools/marks.py) and is there again the next time. With
VIDEO, a clear point such as a shoe can be followed to the next beat, picture by picture; it stays as a question until somebody has looked at it.

It opens in a browser, and is there for this computer alone, until it is stopped with Ctrl+C.
"""

import http.server
import json
import pathlib
import re
import sys
import threading
import webbrowser

import numpy as np

import poses
import studio_camera
import trio_dance
from marks import DANCERS, Marks
from movement import Wrong

PORT = 8472
WINDOW, BACK, ALIKE = 21, 1.5, 0.6  # pixels: how much around a point is followed, and how near it has to come out when followed back again; and how much its surroundings have to look as they did


def followed(pictures, at):
    """Where a point has gone from the first of these pictures to the last, or None if it was lost."""
    import cv2
    first = now = np.array([[at]], np.float32)
    how = {"winSize": (WINDOW, WINDOW), "maxLevel": 3}
    for one, other in zip(pictures, pictures[1:]):
        then, there, _ = cv2.calcOpticalFlowPyrLK(one, other, now, None, **how)
        back, again, _ = cv2.calcOpticalFlowPyrLK(other, one, then, None, **how)
        if not (there.all() and again.all()) or np.abs(back - now).max() > BACK:
            return None
        now = then
    size = (WINDOW, WINDOW)
    before, after = (cv2.getRectSubPix(picture, size, tuple(map(float, where[0, 0]))).astype(float).ravel() for picture, where in ((pictures[0], first), (pictures[-1], now)))
    if before.std() < 2 or after.std() < 2 or np.corrcoef(before, after)[0, 1] < ALIKE:
        return None
    return now[0, 0].astype(float)


def part_of(beat):
    """Of the song."""
    return [name for name, first in trio_dance.PARTS.items() if first <= int(beat[:3])][-1]


class Desk:
    """What the page works on."""

    def __init__(self, beats, marks, video=None):
        self.beats, self.video, self.marks, self.busy = pathlib.Path(beats), video, Marks(marks), threading.Lock()
        try:
            self.cameras = json.loads((self.beats / studio_camera.CAMERAS).read_text(encoding="utf-8"))
        except OSError:
            raise Wrong(f"There are no beats in {beats}; tools/studio_camera.py makes them.") from None
        self.names = list(self.cameras)
        if video is not None and not pathlib.Path(video).is_file():
            raise Wrong(f"There is no video {video}.")

    def about(self):
        return {"beats": [{"name": name, "second": one["second"], "part": part_of(name)} for name, one in self.cameras.items()], "dancers": DANCERS, "joints": poses.JOINTS, "follows": self.video is not None,
                "limbs": {limb: ends for limb, ends in poses.LIMBS.items() if limb not in ("hips", "trunk")}, "tellable": list(poses.LIMBS)}

    def picture(self, name):
        return (self.beats / f"{name}.jpg").read_bytes() if name in self.cameras else None

    def do(self, said):
        """One thing that was done on the page. Gives what there is of that dancer at that beat now."""
        try:
            what, who, beat, mirrored = said["do"], said["who"], said["beat"], bool(said.get("mirrored"))
            if beat not in self.cameras:
                raise Wrong(f"There is no beat {beat}.")
            with self.busy:
                if what == "set":
                    self.marks.set(who, beat, said["joint"], said["at"], mirrored, bool(said.get("hidden")))
                elif what == "hide":
                    self.marks.hide(who, beat, said["joint"], bool(said["hidden"]), mirrored)
                elif what == "take back":
                    self.marks.take_back(who, beat, said["joint"], mirrored)
                elif what == "seen":
                    self.marks.seen(who, beat)
                elif what == "stands":
                    self.marks.stands(who, beat, said["foot"], said["does"])
                elif what == "tell":
                    self.marks.tell(who, beat, said["limb"], said["side"])
                elif what == "follow":
                    beat = self.follow(who, beat, said["joint"], mirrored)
                else:
                    raise Wrong(f"Nobody knows how to {what}.")
                return self.marks.of(who, beat)
        except (KeyError, TypeError, ValueError) as wrong:
            raise Wrong(f"That was not understood: {wrong}") from None

    def follow(self, who, beat, joint, mirrored):
        """Sets the mark of the next beat to where the point has gone."""
        import cv2
        k, one = self.names.index(beat), self.marks.of(who, beat).get("mirror" if mirrored else "joints", {}).get(joint, {})
        if self.video is None or k + 1 == len(self.names) or "at" not in one:
            raise Wrong("There is nothing to follow, or nowhere to.")
        after = self.names[k + 1]
        if joint in self.marks.of(who, after).get("mirror" if mirrored else "joints", {}):
            raise Wrong(f"{joint} is marked at {after} already, or hidden there.")
        film = cv2.VideoCapture(str(self.video))
        first, last = (round(self.cameras[name]["second"] * film.get(cv2.CAP_PROP_FPS)) for name in (beat, after))
        film.set(cv2.CAP_PROP_POS_FRAMES, first)
        pictures = [picture for done, picture in (film.read() for _ in range(last - first + 1)) if done]
        if len(pictures) < last - first + 1:
            raise Wrong(f"{self.video} cannot be read from {beat} to {after}.")
        pictures = [cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY) for picture in pictures]
        studio = self.studio()
        there = self.through(np.linalg.inv(self.back(studio, beat)), one["at"])
        gone = followed(pictures, there)
        if gone is None:
            raise Wrong(f"{joint} was lost on the way to {after}. Set it there by hand.")
        self.marks.set(who, after, joint, self.through(self.back(studio, after), gone), mirrored, followed=True)
        return after

    def studio(self):
        """Of the camera by which the beats were lined up."""
        about = self.beats / "studio.json"
        if not about.exists():
            raise Wrong(f"{about} is missing; tools/studio_camera.py writes it.")
        return poses.Studio.read(about)

    def back(self, studio, beat):
        return studio_camera.back_to_the_first(studio, np.radians(self.cameras[beat]["turned"]))

    @staticmethod
    def through(matrix, at):
        x, y, z = matrix @ [*at, 1]
        return np.array([x / z, y / z])


def serve(desk, port=PORT):
    class Answers(http.server.BaseHTTPRequestHandler):
        def ours(self):
            """Nobody else's page is to look at the marks or change them."""
            mine = f"127.0.0.1:{self.server.server_port}"
            return self.headers.get("Host") == mine and self.headers.get("Origin", f"http://{mine}") == f"http://{mine}"

        def answer(self, status, kind, content):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "max-age=600" if kind == "image/jpeg" else "no-store")
            self.end_headers()
            self.wfile.write(content)

        def say(self, status, what):
            self.answer(status, "application/json", json.dumps(what).encode())

        def do_GET(self):
            picture = re.fullmatch(r"/beats/([0-9]{3}\.[1-4])\.jpg", self.path)
            if not self.ours():
                self.say(403, "This is for the page alone.")
            elif self.path == "/":
                self.answer(200, "text/html; charset=utf-8", PAGE.encode())
            elif self.path == "/about":
                self.say(200, desk.about())
            elif self.path == "/marks":
                self.say(200, desk.marks.all)
            elif picture and (content := desk.picture(picture[1])):
                self.answer(200, "image/jpeg", content)
            else:
                self.say(404, "There is no such thing here.")

        def do_POST(self):
            said = self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 100_000))
            if not self.ours():
                return self.say(403, "This is for the page alone.")
            try:
                self.say(200, desk.do(json.loads(said)))
            except (Wrong, ValueError) as wrong:
                self.say(400, str(wrong))
            except OSError as wrong:
                self.say(500, f"NOT kept, the file of the marks cannot be written: {wrong}")

        def log_message(self, *_):
            pass

    class Alone(http.server.ThreadingHTTPServer):
        allow_reuse_address = False  # or Windows lets a second one answer at the same address, and each would write over what the other has kept
    return Alone(("127.0.0.1", port), Answers)


PAGE = r"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Joints on the beats</title><style>
*{box-sizing:border-box}body{margin:0;height:100vh;display:grid;grid-template:auto 1fr/1fr 292px;font:14px/1.4 "Segoe UI",sans-serif;background:#15171b;color:#e7e9ee}
header{grid-column:1/3;display:flex;gap:8px;align-items:center;padding:8px 12px;background:#1d2026;flex-wrap:wrap}h1{font-size:20px;margin:0 8px 0 0;min-width:320px;font-weight:600;font-variant-numeric:tabular-nums}
button,input{font:inherit;color:inherit;background:#2a2e37;border:1px solid #3d434f;border-radius:5px;padding:4px 10px;cursor:pointer}button:hover{background:#363b47}button.on{background:#e8c25a;color:#191a1d;border-color:#e8c25a}
button:focus-visible,input:focus-visible{outline:2px solid #8ec5ff}canvas{width:100%;height:100%;display:block;cursor:crosshair}#stage{min-width:0;min-height:0;position:relative}
#word{position:absolute;left:12px;bottom:12px;background:#000b;padding:5px 10px;border-radius:5px;max-width:80%}#word:empty{display:none}
aside{overflow:auto;padding:10px;background:#1d2026}aside h2{font-size:13px;margin:12px 0 5px;color:#aeb5c2}.joints{display:grid;grid-template-columns:1fr 1fr;gap:3px}.joints button{text-align:left;padding:3px 7px}
.joints button.set::after{content:" \2713";color:#7ddc93}.joints button.hidden::after{content:" hidden";color:#aeb5c2;font-size:12px}.joints button.ask::after{content:" ?";color:#ff9d5c}.joints button.on::after{color:inherit}
.told{display:grid;grid-template-columns:1fr auto auto;gap:3px;align-items:center}.told button{padding:1px 7px;font-size:12px}kbd{background:#2a2e37;border-radius:3px;padding:0 5px}p{margin:4px 0}</style>
<header><h1 id="when"></h1><button id="before" title="Left arrow">&larr; beat</button><button id="after" title="Right arrow">beat &rarr;</button><label>go to bar <input id="bar" size="5" placeholder="83.1"></label>
<span id="dancers"></span><button id="mirror" title="M">In the mirror</button></header>
<div id="stage"><canvas id="c"></canvas><div id="word" role="status"></div></div>
<aside><h2>Joint to set (her own left and right)</h2><div class="joints" id="joints"></div>
<p><button id="hide">Hidden (H)</button> <button id="back">Take back (Del)</button></p><p><button id="follow">Follow to the next beat (F)</button></p><p><button id="seen">Looked at, all right (Enter)</button></p>
<h2>Ball of the foot on the floor</h2><div id="feet"></div><h2>Its far end comes nearer / goes away</h2><div class="told" id="told"></div>
<h2>How</h2><p>Click sets the joint, and goes on to the next. Drag a mark to move it.</p><p>Wheel: closer. Right button: move the picture. <kbd>0</kbd> all of it. <kbd>1</kbd> to <kbd>3</kbd> dancer.</p><p>Orange with a question mark was followed by itself, and counts once you have looked at it.</p></aside>
<script>
const $=id=>document.getElementById(id),c=$("c"),g=c.getContext("2d"),picture=new Image();
const COLOURS={Sunbringer:"#ffd75e","Campus-Lead":"#5ec8ff",Lindverne:"#ff8ad8"};
const NAMES={Thigh:"hip",Calf:"knee",Foot:"ankle",Toe0:"ball of foot",UpperArm:"shoulder",Forearm:"elbow",Hand:"wrist",Finger2:"knuckles"};
const called=j=>{const[a,b]=j.split(" ");return b?a+" "+NAMES[b]:j};
let about,marks,at=0,who,joint,mirrored=false,scale=1,x0=0,y0=0,drag=null;
const beat=()=>about.beats[at].name,there=(w=who)=>(marks[w]||{})[beat()]||{},side=(w=who,m=mirrored)=>there(w)[m?"mirror":"joints"]||{};
const word=t=>{$("word").textContent=t||""};
async function act(more){const b=more.beat||beat(),w=who,to=more.do=="follow"?about.beats[at+1]?.name:b;let r,a;
 try{r=await fetch("/do",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({who:w,beat:b,mirrored,...more})});a=await r.json()}
 catch{word("NOT kept: the program behind this page does not answer. Start it again and load the page anew.");return false}
 if(!r.ok){word(a);return false}word("");(marks[w]=marks[w]||{})[to]=a;show();return true}
function show(){const one=about.beats[at];$("when").textContent=`Bar ${+one.name.slice(0,3)}, beat ${one.name[4]} \u00b7 ${one.second.toFixed(2)} s \u00b7 ${one.part}`;
 for(const b of $("dancers").children)b.className=b.value==who?"on":"";$("mirror").className=mirrored?"on":"";
 for(const b of $("joints").children){const m=side()[b.value];b.className=(b.value==joint?"on ":"")+(m?m.hidden?"hidden":m.followed?"ask":"set":"")}
 for(const b of $("feet").children)b.className=(there().stands||{})[b.value]?"on":"";
 for(const b of $("told").querySelectorAll("button"))b.className=(there().told||{})[b.name]==b.value?"on":"";$("follow").hidden=!about.follows;draw()}
function draw(){const r=devicePixelRatio;c.width=c.clientWidth*r;c.height=c.clientHeight*r;g.setTransform(scale*r,0,0,scale*r,x0*r,y0*r);g.imageSmoothingEnabled=scale<3;if(picture.complete&&picture.naturalWidth)g.drawImage(picture,0,0);
 for(const w of Object.keys(about.dancers))for(const m of[false,true]){const s=side(w,m),mine=w==who&&m==mirrored;g.globalAlpha=mine?1:.4;g.strokeStyle=COLOURS[w];g.lineWidth=1.5/scale;
  for(const[a,b]of[...Object.values(about.limbs),["L Thigh","R Thigh"],["L Thigh","Neck"],["R Thigh","Neck"]])if(s[a]?.at&&s[b]?.at){g.beginPath();g.moveTo(...s[a].at);g.lineTo(...s[b].at);g.stroke()}
  for(const[j,o]of Object.entries(s))if(o.at){const R=(mine&&j==joint?6:4)/scale;g.beginPath();g.arc(...o.at,R,0,7);g.lineWidth=1.5/scale;g.strokeStyle=o.followed?"#ff9d5c":mine&&j==joint?"#fff":COLOURS[w];if(o.hidden)g.setLineDash([2/scale,2/scale]);g.stroke();g.setLineDash([]);
   g.fillStyle=g.strokeStyle;g.fillRect(o.at[0]-.6/scale,o.at[1]-.6/scale,1.2/scale,1.2/scale);if(mine&&(j==joint||scale>1.6)){g.font=`${12/scale}px "Segoe UI"`;g.fillText(called(j)+(o.followed?" ?":""),o.at[0]+8/scale,o.at[1]-6/scale)}}}
 g.globalAlpha=1}
function go(k){if(k<0||k>=about.beats.length)return;at=k;word("");picture.src=`/beats/${beat()}.jpg`;location.hash=beat();for(const d of[1,-1])if(about.beats[k+d])new Image().src=`/beats/${about.beats[k+d].name}.jpg`;show()}
function whole(){scale=Math.min(c.clientWidth/1920,c.clientHeight/1080);x0=(c.clientWidth-1920*scale)/2;y0=(c.clientHeight-1080*scale)/2;draw()}
const pixel=e=>{const r=c.getBoundingClientRect();return[(e.clientX-r.left-x0)/scale,(e.clientY-r.top-y0)/scale]};
const next=()=>{const j=about.joints,k=j.indexOf(joint);joint=j.slice(k+1).find(n=>!side()[n])||joint};
c.onwheel=e=>{e.preventDefault();const[x,y]=pixel(e),s=Math.min(12,Math.max(.2,scale*Math.exp(-e.deltaY/500)));x0+=x*(scale-s);y0+=y*(scale-s);scale=s;draw()};
c.oncontextmenu=e=>e.preventDefault();
c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);if(e.button){drag={pan:[e.clientX-x0,e.clientY-y0]};return}const p=pixel(e);let near=null,far=9/scale;
 for(const[j,o]of Object.entries(side()))if(o.at){const d=Math.hypot(o.at[0]-p[0],o.at[1]-p[1]);if(d<far){far=d;near=j}}
 if(near){joint=near;drag={joint:near,from:p,was:side()[near].at,hidden:side()[near].hidden};show()}else{const j=joint;act({do:"set",joint:j,at:p}).then(ok=>{if(ok){if(joint==j)next();show()}})}};
c.onpointermove=e=>{if(!drag)return;if(drag.pan){x0=e.clientX-drag.pan[0];y0=e.clientY-drag.pan[1]}else{const p=pixel(e);side()[drag.joint].at=[drag.was[0]+p[0]-drag.from[0],drag.was[1]+p[1]-drag.from[1]];drag.moved=true}draw()};
c.onpointerup=()=>{const d=drag;drag=null;if(d?.moved){const s=side(),j=d.joint;act({do:"set",joint:j,at:s[j].at,hidden:!!d.hidden}).then(ok=>{if(!ok){s[j].at=d.was;draw()}})}};
const does={ArrowLeft:()=>go(at-1),ArrowRight:()=>go(at+1),m:()=>{mirrored=!mirrored;show()},0:whole,h:()=>act({do:"hide",joint,hidden:!side()[joint]?.hidden}),Delete:()=>act({do:"take back",joint}),Enter:()=>act({do:"seen"}),
 f:async()=>{word("Following\u2026");const k=at;if(await act({do:"follow",joint})&&at==k&&!drag)go(k+1)}};
onkeydown=e=>{if(e.target.tagName=="INPUT"||e.ctrlKey||e.altKey||drag)return;const k=e.key.length==1?e.key.toLowerCase():e.key,w=Object.keys(about.dancers)[k-1];if(k!="0"&&w){who=w;show()}else if(does[k]){e.preventDefault();does[k]()}};
const button=(text,value,does,into)=>{const b=document.createElement("button");b.textContent=text;b.value=value;b.onclick=()=>{does(b);b.blur()};into.append(b);return b};
(async()=>{about=await(await fetch("/about")).json();marks=await(await fetch("/marks")).json();who=Object.keys(about.dancers)[0];joint=about.joints[0];
 for(const[w,n]of Object.entries(about.dancers)){button(n,w,()=>{who=w;show()},$("dancers")).style.borderLeft=`5px solid ${COLOURS[w]}`}
 for(const j of about.joints)button(called(j),j,()=>{joint=j;show()},$("joints"));
 for(const x of"LR")button(x=="L"?"Left":"Right",x,()=>act({do:"stands",foot:x,does:(there().stands||{})[x]?null:true}),$("feet"));
 for(const l of about.tellable){const n=document.createElement("span");n.textContent=l;$("told").append(n);for(const[t,v]of[["nearer",-1],["away",1]])button(t,v,()=>act({do:"tell",limb:l,side:(there().told||{})[l]==v?null:v}),$("told")).name=l}
 for(const[id,k]of[["before","ArrowLeft"],["after","ArrowRight"],["mirror","m"],["hide","h"],["back","Delete"],["follow","f"],["seen","Enter"]])$(id).onclick=()=>{does[k]();$(id).blur()};
 $("bar").onchange=()=>{const[b,q]=$("bar").value.split(/[. ,]+/),k=about.beats.findIndex(o=>o.name==`${String(+b).padStart(3,"0")}.${q||1}`);if(k<0)word("There is no such beat.");else go(k);$("bar").blur()};
 picture.onload=draw;onresize=draw;go(Math.max(0,about.beats.findIndex(o=>o.name==location.hash.slice(1))));whole()})();
</script></html>"""


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    try:
        server = serve(Desk(*sys.argv[1:]))
    except (Wrong, OSError) as wrong:
        sys.exit(str(wrong))
    address = f"http://127.0.0.1:{server.server_port}/"
    print(f"The page is at {address}. Ctrl+C ends it; what was set is kept.", flush=True)
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
