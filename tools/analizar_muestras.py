"""Datos técnicos de las muestras para el sitio: genera src/analisis.json.

Calcula sample rate, canales, duración, pico y RMS en dBFS y una envolvente
reducida para dibujar la forma de onda en el reproductor.

No calcula frecuencia fundamental: ese análisis se hace con el script de
análisis espectral de la investigación (método descripto en Peralta, 2026)
y sus resultados se cargan a mano en el campo f0 de src/muestras.json.

Uso: python3 tools/analizar_muestras.py <carpeta_aif> <salida_json>
Los archivos deben llamarse *_N.aif (N = número de muestra).
"""
import json
import re
import sys
from pathlib import Path

import librosa
import numpy as np

BINS_ONDA = 400


def analizar(ruta):
    y_st, sr = librosa.load(ruta, sr=None, mono=False)
    y = librosa.to_mono(y_st)
    pico = float(np.max(np.abs(y_st)))
    rms = float(np.sqrt(np.mean(y ** 2)))
    bloques = np.array_split(np.abs(y), BINS_ONDA)
    env = np.array([b.max() if len(b) else 0 for b in bloques])
    env = env / env.max() if env.max() > 0 else env
    return {
        "sample_rate_hz": int(sr),
        "canales": int(y_st.shape[0]) if y_st.ndim > 1 else 1,
        "duracion_s": round(len(y) / sr, 2),
        "pico_dbfs": round(20 * np.log10(pico), 1),
        "rms_dbfs": round(20 * np.log10(rms), 1),
        "onda": [round(float(v), 3) for v in env],
    }


def main(carpeta, salida):
    out = {}
    for ruta in sorted(Path(carpeta).glob("*.aif")):
        n = int(re.search(r"_(\d+)\.aif$", ruta.name).group(1))
        out[str(n)] = analizar(str(ruta))
        print(n, {k: v for k, v in out[str(n)].items() if k != "onda"})
    Path(salida).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
