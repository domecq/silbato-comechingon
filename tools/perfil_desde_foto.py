"""Extrae el contorno frontal del silbato desde la Figura 1 (vista frontal
sobre terciopelo azul) y lo guarda en milímetros.

    python3 tools/perfil_desde_foto.py <figura_1.jpg> src/perfil_fig1.csv

Método: se descarta la cinta métrica (x > 1330 px), se separa la pieza del
fondo por color (el terciopelo es azul y saturado, la pieza clara y poco
saturada), se toma la mayor región conectada y se rellenan sus huecos (el
orificio frontal). Para cada fila se registran el borde izquierdo y el derecho.

Escala: la foto tiene perspectiva (la pieza está más cerca de la cámara que
la cinta), así que no se usa la cinta. Se escala el largo a 55 mm y el ancho
máximo a 30 mm, que son las medidas publicadas de la pieza (Peralta, 2026).
La forma relativa del contorno es la de la fotografía.
"""
import sys

import cv2
import numpy as np

LARGO_MM, ANCHO_MM = 55.0, 30.0


def mascara(ruta):
    im = cv2.imread(ruta)[:, :1330]
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    h, s, v = (hsv[..., i].astype(int) for i in range(3))
    fondo = (h > 100) & (h < 140) & (s > 40)
    m = ((v > 110) & ~fondo).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    m = (lab == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8) * 255
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    llena = np.zeros_like(m)
    cv2.drawContours(llena, cnts, -1, 255, -1)
    return llena > 0


def main(foto, salida):
    m = mascara(foto)
    filas = np.where(m.any(1))[0]
    y0, y1 = filas[0], filas[-1]
    xs = [np.where(m[y])[0] for y in range(y0, y1 + 1)]
    izq = np.array([x[0] for x in xs], float)
    der = np.array([x[-1] for x in xs], float)
    ancho_px = (der - izq).max()
    centro_px = (izq + der)[np.argmax(der - izq)] / 2
    ky = LARGO_MM / (y1 - y0)
    kx = ANCHO_MM / ancho_px
    # z = 0 en el extremo roto (abajo en la foto), z = 55 en la boca (arriba)
    z = (y1 - np.arange(y0, y1 + 1)) * ky
    xl = (izq - centro_px) * kx
    xr = (der - centro_px) * kx
    orden = np.argsort(z)
    datos = np.column_stack([z[orden], xl[orden], xr[orden]])
    np.savetxt(salida, datos, delimiter=",", fmt="%.3f",
               header="z_mm,borde_izq_mm,borde_der_mm", comments="")
    print(f"{len(datos)} filas; escala x {kx:.4f} mm/px, y {ky:.4f} mm/px "
          f"(relación {kx / ky:.3f})")


if __name__ == "__main__":
    main(*sys.argv[1:])
