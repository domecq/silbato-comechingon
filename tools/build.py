"""Genera el sitio estático en dist/.

    python3 tools/build.py

Entradas:
  src/plantilla.html.j2   plantilla única para todos los idiomas
  src/textos.yaml         textos por idioma
  src/versiones.yaml      versión vigente y registro de cambios
  src/muestras.json       metadatos editables de cada muestra
  src/analisis.json       datos técnicos y forma de onda (tools/analizar_muestras.py)
  static/                 assets, audio y modelo; se copian tal cual

Salida: dist/index.html (español), dist/en/index.html (inglés), CHANGELOG.md
y los archivos de static/. dist/ se sube completo a cualquier hosting estático.
"""
import argparse
import base64
import json
import shutil
import wave
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

RAIZ = Path(__file__).resolve().parent.parent
SRC, STATIC, DIST = RAIZ / "src", RAIZ / "static", RAIZ / "dist"

# idioma -> (carpeta de salida, prefijo relativo a la raíz, ruta al otro idioma)
IDIOMAS = {
    "es": ("", "", "en/index.html"),
    "en": ("en/", "../", "../index.html"),
}


def fecha_txt(iso, t):
    a, m, d = iso.split("-")
    return t["pie"]["formato_fecha"].format(d=int(d), m=t["pie"]["meses"][int(m) - 1], a=a)


def mmss(s):
    s = int(round(s))
    return f"{s // 60}:{s % 60:02d}"


def bits_wav(ruta):
    with wave.open(str(ruta)) as w:
        return w.getsampwidth() * 8


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vista-previa", action="store_true",
                    help="variante para la vista previa en claude.ai, que no sirve .glb ni .stl: "
                         "el visor carga el modelo como glTF embebido en .json")
    ap.add_argument("--salida", default=None)
    args = ap.parse_args()
    global DIST
    if args.salida:
        DIST = Path(args.salida).resolve()
    textos = yaml.safe_load((SRC / "textos.yaml").read_text())
    versiones = yaml.safe_load((SRC / "versiones.yaml").read_text())
    muestras = json.loads((SRC / "muestras.json").read_text())["muestras"]
    analisis = json.loads((SRC / "analisis.json").read_text())

    ondas = {}
    for m in muestras:
        a = analisis[str(m["id"])]
        m["duracion_s"] = a["duracion_s"]
        m["duracion_txt"] = mmss(a["duracion_s"])
        m["duracion_es"] = f'{a["duracion_s"]:.2f}'.replace(".", ",")
        m["duracion_en"] = f'{a["duracion_s"]:.2f}'
        khz = a["sample_rate_hz"] / 1000
        m["sr_txt"] = {"es": f"{khz:g}".replace(".", ","), "en": f"{khz:g}"}
        m["canales"] = a["canales"]
        m["bits"] = bits_wav(STATIC / "audio" / f'{m["archivo"]}.wav')
        ondas[m["id"]] = a["onda"]

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST)

    env = Environment(loader=FileSystemLoader(SRC), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    plantilla = env.get_template("plantilla.html.j2")

    for lang, (carpeta, raiz, otra) in IDIOMAS.items():
        t = textos[lang]
        vs = [dict(r, fecha_txt=fecha_txt(r["fecha"], t)) for r in versiones]
        js = {k: t["sonido"][k] for k in ("reproducir", "pausar", "copiado")}
        js["meses"] = t["pie"]["meses"]
        js["formato_fecha"] = t["pie"]["formato_fecha"]
        glb = f"modelo/silbato_aprox_v{vs[0]['modelo']}.glb"
        visor_src = raiz + (glb.replace(".glb", ".gltf.json") if args.vista_previa else glb)
        html = plantilla.render(
            visor_src=visor_src,
            t=_marcar_html(t), v=vs[0], versiones=vs, muestras=muestras,
            raiz=raiz, otra_ruta=otra,
            ondas_json=_json_seguro(ondas), textos_js=_json_seguro(js))
        salida = DIST / carpeta / "index.html"
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(html)

    if args.vista_previa:
        _a_gltf_json(DIST / f"modelo/silbato_aprox_v{versiones[0]['modelo']}.glb")
        for f in (DIST / "modelo").glob("*"):
            if f.suffix in (".glb", ".stl"):
                f.unlink()
    _changelog(versiones)
    print(f"dist/ generado, versión {versiones[0]['version']}")


def _a_gltf_json(glb):
    """GLB -> glTF con el buffer embebido como data URI, guardado como .json."""
    import pygltflib
    g = pygltflib.GLTF2().load(str(glb))
    datos = g.binary_blob()
    g.buffers[0].uri = "data:application/octet-stream;base64," + base64.b64encode(datos).decode()
    g._glb_data = None
    glb.with_suffix(".gltf.json").write_text(g.to_json())


def _marcar_html(t):
    """La cita lleva cursiva y marcadores: se marca como HTML seguro."""
    from markupsafe import Markup
    t = json.loads(json.dumps(t))
    t["creditos"]["citar"] = Markup(t["creditos"]["citar"])
    return t


def _json_seguro(obj):
    from markupsafe import Markup
    return Markup(json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
                  .replace("<", "\\u003c"))


def _changelog(versiones):
    lineas = ["# Registro de cambios", ""]
    for r in versiones:
        lineas += [f"## {r['version']} · {r['fecha']}", ""]
        lineas += [f"* {c}" for c in r["cambios"]["es"]] + [""]
    (RAIZ / "CHANGELOG.md").write_text("\n".join(lineas))


if __name__ == "__main__":
    main()
