# Silbato comechingón de San Lorenzo · sitio

Sitio estático con la ficha de la pieza, las muestras sonoras, las fotografías
y el modelo 3D aproximado. No necesita servidor ni base de datos: `dist/` se
sube tal cual a cualquier hosting estático.

## Estructura

```
src/plantilla.html.j2   plantilla única (genera español e inglés)
src/textos.yaml         todos los textos, por idioma
src/versiones.yaml      versión vigente y registro de cambios
src/muestras.json       metadatos de cada muestra (título, descripción, registro, f0)
src/analisis.json       duración, formato y forma de onda (generado)
static/                 css, js, fuentes, imágenes, audio y modelo
tools/build.py          genera dist/
tools/analizar_muestras.py   genera src/analisis.json desde los AIFF
tools/modelo_v0_1.py    genera el modelo 3D v0.1 (GLB; el STL queda fuera del repo)
```

## Generar el sitio

```
pip install jinja2 pyyaml
python3 tools/build.py
python3 -m http.server --directory dist   # vista previa en http://localhost:8000
```

## Publicación (GitHub Pages)

El workflow `.github/workflows/pages.yml` genera `dist/` y lo publica en cada
push a `main`. Con el dominio propio configurado en el repositorio
`domecq.github.io`, este sitio queda en `nicolasperalta.ar/silbato-comechingon/`.

## Publicar en otro hosting

Cualquiera de estas opciones sirve el contenido de `dist/`:

* **GitHub Pages**: subir el repositorio y publicar `dist/` (con una Action o
  copiando `dist/` a la rama `gh-pages`). Se le puede asignar un dominio propio.
* **Netlify / Cloudflare Pages**: arrastrar la carpeta `dist/` o conectar el
  repositorio con el comando `python3 tools/build.py` y carpeta `dist`.
* **Hosting tradicional**: subir `dist/` por FTP a la carpeta pública.

## Enlaces estables (no cambiar)

El trabajo y el museo enlazan a estas direcciones; se mantienen entre versiones:

* `/#audios` sección de sonido; `/#muestra-1` … `/#muestra-7` cada muestra
* `/audio/silbato_muestra_N.wav` y `.mp3` archivos de referencia
* `/#modelo-3d` visor; `/en/index.html` versión en inglés (mismas anclas)

## Versionado

1. Editar `src/versiones.yaml`: agregar una entrada arriba con versión, fecha y cambios.
2. `python3 tools/build.py`
3. `git commit -am "v0.2.0: ..."` y `git tag v0.2.0`

Un modelo 3D nuevo se agrega como archivo nuevo (`silbato_aprox_v0.2.glb`, o
`silbato_fotogrametria_v1.0.glb`) y se indica en el campo `modelo` de la
versión; los anteriores quedan en el repositorio.

## Cargar el análisis de frecuencia fundamental

Completar el campo `f0` de cada muestra en `src/muestras.json` con el texto a
mostrar (por ejemplo `"1858,6 Hz · A#6 −6 cents"`) y regenerar.

## Modelos externos

Un GLB hecho con otra herramienta se prepara para el visor con
`tools/preparar_modelo_web.py` (orientación, centrado, color y material, sin
tocar la geometría). Los archivos originales y los STL no se guardan en el
repositorio (modelo con derechos reservados; ver LICENCIAS.md). El visor
muestra la pieza acostada (boca a la izquierda), como en las figuras 2 a 5.
