import json
import tempfile
import webbrowser
from pathlib import Path


def rotate_bridge(data, point, rotation=None):
    from copy import deepcopy

    if point not in data.get("bridges", []):
        raise ValueError("Sélectionnez une case de pont.")
    previous = next(
        (
            item["rotation"]
            for item in data.get("bridge_rotations", [])
            if item["position"] == point
        ),
        0,
    )
    angle = (previous + 90) % 360 if rotation is None else rotation
    if type(angle) is not int or angle not in (0, 90, 180, 270):
        raise ValueError("Rotation : 0, 90, 180 ou 270 degrés.")
    result = deepcopy(data)
    result["bridge_rotations"] = [
        item for item in result.get("bridge_rotations", []) if item["position"] != point
    ] + [{"position": point[:], "rotation": angle}]
    return result


def preview_html(maps, selected):
    web = Path(__file__).parent / "web"
    encoded = json.dumps(
        {"maps": maps, "selected": selected}, ensure_ascii=False
    ).replace("<", "\\u003c")
    style = (web / "style.css").read_text(encoding="utf-8")
    artwork = (web / "map_artwork.js").read_text(encoding="utf-8")
    scripts = "\n".join(
        (web / name).read_text(encoding="utf-8").replace("</script", "<\\/script")
        for name in (
            "models_3d_data.js",
            "models_3d.js",
            "scene_3d.js",
            "builder_preview_3d.js",
        )
    )
    return (
        """<!doctype html><html lang="fr"><meta charset="utf-8"><title>Aperçu du builder</title><style>"""
        + style
        + """
body{padding:12px}header{flex-wrap:wrap}#scene{height:calc(100vh - 110px)}#scene svg{height:100%;max-height:none;border-radius:0;touch-action:none}select{width:auto;max-width:45vw}label{display:flex;align-items:center;gap:8px}input{width:auto}button{padding:7px 12px}p{margin:6px 0;font-size:.85rem}
.builder-preview-3d{display:block;width:100%;height:100%;touch-action:none}.builder-preview-markers{position:absolute;inset:0;pointer-events:none;overflow:hidden}.builder-preview-markers span{position:absolute;transform:translate(-50%,-50%);white-space:nowrap;background:#202923e8;color:#fff4d6;padding:3px 6px;border-radius:4px;font-size:12px}#scene{position:relative;overflow:hidden}
</style><header><select id="map" aria-label="Carte"></select><button id="less">−</button><button id="more">+</button><button id="reset">Vue entière</button><button id="mode" aria-pressed="false">Passer en 3D</button><label><input type="checkbox" id="markers" checked>Repères PNJ / spawns / TP</label></header><p>Aperçu des modifications courantes · molette pour zoomer, glisser pour déplacer la vue. <span id="renderer-status"></span></p><div id="scene"></div><script type="application/json" id="snapshot">"""
        + encoded
        + """</script><script>"""
        + artwork
        + "\n"
        + scripts
        + """
const snapshot = JSON.parse(document.getElementById("snapshot").textContent);
const choice = document.getElementById("map"), scene = document.getElementById("scene");
for (const [id,map] of Object.entries(snapshot.maps)) { const option = document.createElement("option"); option.value=id; option.textContent=map.name+" ["+id+"]"; choice.append(option); }
choice.value=snapshot.selected;
let camera, dragging, preview3D = null;
const mode = document.getElementById("mode"), status = document.getElementById("renderer-status");
const markers = () => document.getElementById("markers").checked;
function view() { scene.querySelector("svg").setAttribute("viewBox", `${camera.x-camera.width/2} ${camera.y-camera.height/2} ${camera.width} ${camera.height}`); }
function draw() { const map=snapshot.maps[choice.value]; if(preview3D){preview3D.reset(map);preview3D.draw(markers());return;} scene.replaceChildren(renderStaticMap(map,document.getElementById("markers").checked)); camera={x:map.width*20,y:map.height*20,width:map.width*40,height:map.height*40}; view(); }
function zoom(factor) { if(preview3D){preview3D.zoom(factor);preview3D.draw(markers());return;} const map=snapshot.maps[choice.value]; camera.width=Math.max(80,Math.min(map.width*40,camera.width*factor)); camera.height=camera.width*map.height/map.width; view(); }
function switchMode() {
  if (preview3D) {
    preview3D.dispose(); preview3D=null;
    mode.textContent="Passer en 3D";mode.setAttribute("aria-pressed","false");
    status.textContent="Vue 2D.";draw();return;
  }
  preview3D=globalThis.createBuilderMapPreview?.(scene);
  if (!preview3D) {status.textContent="WebGL indisponible : vue 2D conservée.";draw();return;}
  mode.textContent="Passer en 2D";mode.setAttribute("aria-pressed","true");
  status.textContent="Vue 3D · modèles du jeu.";draw();
}
mode.onclick=switchMode;
choice.onchange=draw;
document.getElementById("markers").onchange=()=>preview3D?preview3D.draw(markers()):draw();
window.addEventListener("resize",()=>{if(preview3D)preview3D.draw(markers());});
document.getElementById("more").onclick=()=>zoom(.8); document.getElementById("less").onclick=()=>zoom(1.25); document.getElementById("reset").onclick=draw;
scene.onwheel=event=>{event.preventDefault();zoom(event.deltaY>0?1.25:.8);};
scene.onpointerdown=event=>{ dragging=preview3D?[event.clientX,event.clientY]:[event.clientX,event.clientY,camera.x,camera.y];scene.setPointerCapture(event.pointerId);};
scene.onpointermove=event=>{if(!dragging)return;if(preview3D){preview3D.pan(event.clientX-dragging[0],event.clientY-dragging[1]);dragging=[event.clientX,event.clientY];preview3D.draw(markers());return;}const svg=scene.querySelector("svg"), point=svg.createSVGPoint();point.x=event.clientX;point.y=event.clientY;const current=point.matrixTransform(svg.getScreenCTM().inverse());point.x=dragging[0];point.y=dragging[1];const start=point.matrixTransform(svg.getScreenCTM().inverse());camera.x=dragging[2]-(current.x-start.x);camera.y=dragging[3]-(current.y-start.y);view();};
scene.onpointerup=()=>{dragging=null;};scene.onpointercancel=()=>{dragging=null;};if(globalThis.WebGLRenderingContext)switchMode();else draw();
</script></html>"""
    )


def open_preview(maps, selected):
    path = Path(tempfile.mkdtemp(prefix="rpg-map-preview-")) / "preview.html"
    path.write_text(preview_html(maps, selected), encoding="utf-8")
    webbrowser.open(path.as_uri())
    return path
