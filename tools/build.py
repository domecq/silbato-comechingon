"""Genera el sitio estático en dist/.

    python3 tools/build.py

Entradas:
  src/plantilla.html.j2   plantilla única para todos los idiomas
  src/textos.yaml         textos por idioma
  src/versiones.yaml      versión vigente y registro de cambios
  src/muestras.json       metadatos editables de cada muestra
  src/analisis.json       datos técnicos y forma de onda (tools/analizar_muestras.py)
  src/analisis_espectral.json  niveles y rango de altura por muestra (analisis-silbato)
  src/figuras/            histograma de alturas por idioma (figuras.py de analisis-silbato)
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
CONTACTO = "nperalta@gmail.com"  # contacto público del autor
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
                         "el visor carga el GLB codificado en base64 en un .txt")
    ap.add_argument("--salida", default=None)
    args = ap.parse_args()
    global DIST
    if args.salida:
        DIST = Path(args.salida).resolve()
    textos = yaml.safe_load((SRC / "textos.yaml").read_text())
    versiones = [dict(r, modelo=_modelo(r["modelo"]))
                 for r in yaml.safe_load((SRC / "versiones.yaml").read_text())]
    muestras = json.loads((SRC / "muestras.json").read_text())["muestras"]
    analisis = json.loads((SRC / "analisis.json").read_text())
    espectral = json.loads((SRC / "analisis_espectral.json").read_text())["muestras"]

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
        m["espectral"] = espectral.get(str(m["id"]))

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST)

    env = Environment(loader=FileSystemLoader(SRC), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["num"] = num
    env.filters["nota"] = nota
    plantilla = env.get_template("plantilla.html.j2")

    for lang, (carpeta, raiz, otra) in IDIOMAS.items():
        t = textos[lang]
        vs = [dict(r, fecha_txt=fecha_txt(r["fecha"], t)) for r in versiones]
        js = {k: t["sonido"][k] for k in ("reproducir", "pausar", "copiado")}
        js["meses"] = t["pie"]["meses"]
        js["formato_fecha"] = t["pie"]["formato_fecha"]
        glb = f"modelo/{vs[0]['modelo']['glb']}"
        visor_src = raiz + (glb.replace(".glb", ".b64.txt") if args.vista_previa else glb)
        html = plantilla.render(
            visor_src=visor_src, contacto=CONTACTO,
            t=_marcar_html(t), v=vs[0], versiones=vs, muestras=muestras,
            raiz=raiz, otra_ruta=otra,
            ondas_json=_json_seguro(ondas), textos_js=_json_seguro(js))
        salida = DIST / carpeta / "index.html"
        salida.parent.mkdir(parents=True, exist_ok=True)
        salida.write_text(html)

    if args.vista_previa:
        glb = DIST / "modelo" / versiones[0]["modelo"]["glb"]
        glb.with_suffix(".b64.txt").write_text(base64.b64encode(glb.read_bytes()).decode())
        for f in (DIST / "modelo").glob("*"):
            if f.suffix in (".glb", ".stl"):
                f.unlink()
    _changelog(versiones)
    print(f"dist/ generado, versión {versiones[0]['version']}")


def num(x, lang, dec=0):
    """Número con separadores del idioma: 1.729,7 (es) o 1,729.7 (en)."""
    txt = f"{x:,.{dec}f}"
    if lang == "es":
        txt = txt.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return txt


NOTAS = {"es": ["Do", "Do#", "Re", "Re#", "Mi", "Fa", "Fa#", "Sol", "Sol#", "La", "La#", "Si"],
         "en": ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]}


def nota(f, lang):
    """Nota temperada más cercana (La4 = 440 Hz) y desvío en cents: La6 \u221230."""
    import math
    midi = 69 + 12 * math.log2(f / 440)
    n = round(midi)
    c = round((midi - n) * 100)
    signo = "+" if c > 0 else ("\u2212" if c < 0 else "\u00b1")
    return f"{NOTAS[lang][n % 12]}{n // 12 - 1} {signo}{abs(c)}"


def _modelo(m):
    """Normaliza la entrada 'modelo' de versiones.yaml.

    Una versión vieja guarda solo el número ("0.3"): es una aproximación
    paramétrica con nombres fijos. Una nueva guarda un diccionario con
    version, tipo (clave de textos.modelo.tipos), glb, stl y, opcional,
    descargable (false oculta las descargas y muestra textos.modelo.solicitar).
    """
    if isinstance(m, str):
        return {"version": m, "tipo": "aprox", "descargable": True,
                "glb": f"silbato_aprox_v{m}.glb", "stl": f"silbato_aprox_v{m}.stl"}
    return {"descargable": True, **m}


def _marcar_html(t):
    """La cita lleva cursiva y marcadores: se marca como HTML seguro."""
    from markupsafe import Markup
    t = json.loads(json.dumps(t))
    t["creditos"]["citar"] = Markup(t["creditos"]["citar"])
    # Las claves que terminan en _html traen marcado propio (negritas, enlaces).
    def marcar(d):
        for k, v in d.items():
            if isinstance(v, dict):
                marcar(v)
            elif k.endswith("_html"):
                d[k] = [Markup(x) for x in v] if isinstance(v, list) else Markup(v)
    marcar(t)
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
