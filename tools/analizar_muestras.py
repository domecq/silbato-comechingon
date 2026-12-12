"""Analiza las muestras del silbato y genera data/analisis.json.

Método (igual al del trabajo, apartado 5): sample rate original, f0 con pYIN
reportada como mediana y desvío estándar sobre los cuadros sonoros, nota
temperada más cercana (A4 = 440 Hz) y desvío en cents. Resolución de pYIN:
1 cent (resolution=0.01) para no cuantizar la mediana. Además calcula pico
y RMS en dBFS y una envolvente reducida para dibujar la forma de onda.

Uso: python3 tools/analizar_muestras.py <carpeta_aif> <salida_json>
Los archivos deben llamarse *_N.aif (N = número de muestra).
"""
import json
import re
import sys
from pathlib import Path

import librosa
import numpy as np

NOTAS = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
BINS_ONDA = 400


def nota_y_cents(f):
    midi = 69 + 12 * np.log2(f / 440.0)
    m = int(round(midi))
    return f"{NOTAS[m % 12]}{m // 12 - 1}", round(float((midi - m) * 100), 1)


def analizar(ruta):
    y_st, sr = librosa.load(ruta, sr=None, mono=False)
    y = librosa.to_mono(y_st)
    pico = float(np.max(np.abs(y_st)))
    rms = float(np.sqrt(np.mean(y ** 2)))

    f0, voiced, _ = librosa.pyin(y, fmin=800, fmax=5000, sr=sr,
                                 frame_length=4096, hop_length=512,
                                 resolution=0.01)
    f0v = f0[voiced & ~np.isnan(f0)]
    res = {
        "sample_rate_hz": int(sr),
        "canales": int(y_st.shape[0]) if y_st.ndim > 1 else 1,
        "duracion_s": round(len(y) / sr, 2),
        "pico_dbfs": round(20 * np.log10(pico), 1),
        "rms_dbfs": round(20 * np.log10(rms), 1),
        "cuadros_sonoros_pct": round(100 * len(f0v) / len(f0), 1),
    }
    if len(f0v):
        med = float(np.median(f0v))
        nota, cents = nota_y_cents(med)
        res.update({
            "f0_mediana_hz": round(med, 1),
            "f0_std_hz": round(float(np.std(f0v)), 1),
            "f0_min_hz": round(float(np.percentile(f0v, 5)), 1),
            "f0_max_hz": round(float(np.percentile(f0v, 95)), 1),
            "nota": nota,
            "cents": cents,
        })
    # envolvente de pico por bloque, normalizada 0..1
    bloques = np.array_split(np.abs(y), BINS_ONDA)
    env = np.array([b.max() if len(b) else 0 for b in bloques])
    env = env / env.max() if env.max() > 0 else env
    res["onda"] = [round(float(v), 3) for v in env]
    return res


def main(carpeta, salida):
    out = {}
    for ruta in sorted(Path(carpeta).glob("*.aif")):
        n = int(re.search(r"_(\d+)\.aif$", ruta.name).group(1))
        out[str(n)] = analizar(str(ruta))
        r = {k: v for k, v in out[str(n)].items() if k != "onda"}
        print(n, r)
    Path(salida).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
