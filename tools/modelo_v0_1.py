"""Modelo 3D aproximado del silbato, versión 0.1.

Reconstrucción a partir de las 7 fotografías del trabajo y de la medida
publicada (55 × 30 mm). No es un registro métrico:
  * el perfil de ancho se midió en píxeles sobre la Figura 1 (vista frontal
    con cinta métrica) y se normalizó a 30 mm de ancho máximo;
  * la profundidad se estimó como 0,85 a 0,92 del ancho según las vistas
    laterales y la vista del canal de insuflación (Figura 6);
  * la cavidad interior y el espesor de pared (3,5 mm) son hipotéticos;
  * la decoración incisa se ubicó a ojo sobre las vistas, como esquema.

Unidades: milímetros. Eje z = largo (0 = extremo roto del orificio de
suspensión, 55 = boca de insuflación). Frente = +y.

Uso: python3 tools/modelo_v0_1.py <salida.glb> [salida.stl]
"""
import sys

import manifold3d as m3
import numpy as np
import trimesh
from scipy.interpolate import PchipInterpolator

LARGO = 55.0
# semiancho (mm) medido sobre la Figura 1, normalizado a 30 mm máximo
PERFIL_Z = [0, 3, 11, 16, 21, 29, 39, 47, 51, 53.5, 54.6, 55]
PERFIL_A = [6.8, 7.3, 7.5, 8.2, 12.2, 14.3, 15.0, 14.5, 13.0, 11.0, 9.2, 8.4]
semiancho = PchipInterpolator(PERFIL_Z, PERFIL_A)
# relación profundidad / ancho: casi circular en el cuello, más plano en el cuerpo
relacion = PchipInterpolator([0, 16, 25, 55], [0.92, 0.92, 0.86, 0.86])

N_THETA = 144
PARED = 3.5
R_BOCA = 6.3          # Figura 6: la boca ocupa casi la mitad del diámetro
R_ORIFICIO = 2.25     # orificio frontal, ~4,5 mm en la Figura 1
Z_ORIFICIO = 41.0
R_SURCO = 0.7         # surco inciso (ancho aprox. 1,4 mm)


def punto(z, th, desplaz=0.0):
    a = float(semiancho(z)) - desplaz
    b = a * float(relacion(z))
    return np.array([a * np.cos(th), b * np.sin(th), z])


def solido_param(z0, z1, desplaz=0.0, paso=0.4):
    """Sólido cerrado a partir de anillos elípticos entre z0 y z1."""
    zs = np.arange(z0, z1 + 1e-9, paso)
    th = np.linspace(0, 2 * np.pi, N_THETA, endpoint=False)
    verts = [punto(z, t, desplaz) for z in zs for t in th]
    verts += [[0, 0, zs[0]], [0, 0, zs[-1]]]
    verts = np.array(verts)
    caras = []
    n = N_THETA
    for i in range(len(zs) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            c, d = a + n, b + n
            caras += [[a, c, b], [b, c, d]]
    ci, cf = len(verts) - 2, len(verts) - 1
    last = (len(zs) - 1) * n
    for j in range(n):
        caras.append([ci, j, (j + 1) % n])
        caras.append([cf, last + (j + 1) % n, last + j])
    tm = trimesh.Trimesh(verts, np.array(caras), process=True)
    tm.fix_normals()
    return a_manifold(tm)


def a_manifold(tm):
    mesh = m3.Mesh(vert_properties=np.asarray(tm.vertices, dtype=np.float32),
                   tri_verts=np.asarray(tm.faces, dtype=np.uint32))
    return m3.Manifold(mesh)


def a_trimesh(man):
    mm = man.to_mesh()
    return trimesh.Trimesh(np.array(mm.vert_properties)[:, :3],
                           np.array(mm.tri_verts), process=True)


def surco(puntos_zt):
    """Surco a lo largo de puntos (z, theta) sobre la superficie."""
    esferas = [m3.Manifold.sphere(R_SURCO, 16).translate(punto(z, t))
               for z, t in puntos_zt]
    tramos = [m3.Manifold.batch_hull([esferas[i], esferas[i + 1]])
              for i in range(len(esferas) - 1)]
    return m3.Manifold.batch_boolean(tramos, m3.OpType.Add)


def linea(z0, z1, th, n=40):
    return [(z, th) for z in np.linspace(z0, z1, n)]


def zigzag(z0, z1, th_c, amp, picos):
    """Zigzag que avanza en z y oscila en theta alrededor de th_c."""
    pts = []
    zs = np.linspace(z0, z1, picos * 2 + 1)
    for k in range(len(zs) - 1):
        ta = th_c + (amp if k % 2 == 0 else -amp)
        tb = th_c + (-amp if k % 2 == 0 else amp)
        for s in np.linspace(0, 1, 14, endpoint=False):
            pts.append((zs[k] + s * (zs[k + 1] - zs[k]), ta + s * (tb - ta)))
    pts.append((zs[-1], th_c + (amp if len(zs) % 2 == 0 else -amp)))
    return pts


def rombo(zc, thc, dz=2.6, dth=0.22):
    return [(zc - dz, thc), (zc, thc + dth), (zc + dz, thc), (zc, thc - dth),
            (zc - dz, thc)]


def construir():
    cuerpo = solido_param(0.0, LARGO)
    cavidad = solido_param(17.0, 51.0, desplaz=PARED)
    boca = m3.Manifold.cylinder(12, R_BOCA, R_BOCA, 64).translate([0, 0, 47])
    orificio = (m3.Manifold.cylinder(14, R_ORIFICIO, R_ORIFICIO, 72)
                .rotate([-90, 0, 0]).translate([0, 0, Z_ORIFICIO]))
    # rotura del extremo inferior (Figura 7): corte oblicuo irregular
    rotura = (m3.Manifold.cube([40, 40, 10], center=True)
              .rotate([14, -9, 0]).translate([0, 0, -3.2]))

    front, back = np.pi / 2, -np.pi / 2
    izq, der = np.pi, 0.0
    surcos = [
        surco(linea(16, Z_ORIFICIO - 3.4, front)),       # línea central frontal
        surco(linea(16, 52, back)),                       # línea central posterior
        # zigzags a ambos lados de las líneas centrales (Figuras 1, 3, 4 y 5)
        surco(zigzag(17, 51, front + 0.95, 0.38, 3)),
        surco(zigzag(17, 51, front - 0.95, 0.38, 3)),
        surco(zigzag(17, 51, back + 0.95, 0.38, 3)),
        surco(zigzag(17, 51, back - 0.95, 0.38, 3)),
        surco(rombo(13.0, izq)),                          # "cabeza" (rombo)
        surco(linea(10.4, 8.2, izq, 8)),                  # pequeña línea del rombo
    ]
    resta = m3.Manifold.batch_boolean(
        [cavidad, boca, orificio, rotura] + surcos, m3.OpType.Add)
    return cuerpo - resta


def main(glb, stl=None):
    pieza = construir()
    tm = a_trimesh(pieza)
    # sin suavizado: el booleano ya sale limpio y el suavizado deforma los bordes
    # presentación glTF: boca arriba (+Y), frente hacia la cámara (+Z)
    tm.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
    tm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0]))
    tm.apply_translation(-tm.bounds.mean(axis=0))
    tm.apply_scale(0.001)  # glTF trabaja en metros
    tm.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            name="arcilla", baseColorFactor=[150, 124, 96, 255],
            roughnessFactor=0.92, metallicFactor=0.0))
    tm.export(glb)
    ext = tm.extents * 1000
    print(f"caras={len(tm.faces)} estanco={tm.is_watertight} "
          f"medidas_mm={ext.round(1)} volumen_cm3={abs(tm.volume) * 1e6:.2f}")
    if stl:
        t2 = tm.copy()
        t2.apply_scale(1000)
        t2.export(stl)


if __name__ == "__main__":
    main(*sys.argv[1:])
