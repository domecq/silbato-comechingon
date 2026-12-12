"""Modelo 3D aproximado del silbato, versión 0.3.

Cambios respecto de la 0.2 (tools/modelo_v0_2.py, que se conserva):
  * se corrige un espejado: en la 0.2 la vista frontal del modelo era la
    imagen especular de la Figura 1;
  * decoración de la cara frontal según las Figuras 1 y 2: el zigzag del
    lado derecho se cierra en un rombo con una pequeña línea interior (el
    remate que el curador lee como cabeza de serpiente); los zigzags son
    más amplios y ocupan la cara, como en la foto.

Cambios de la 0.2 respecto de la 0.1:
  * el contorno frontal ya no son once medidas a ojo: se toma fila por fila
    de la silueta de la Figura 1 (src/perfil_fig1.csv, generado por
    tools/perfil_desde_foto.py), escalada a 55 × 30 mm;
  * el extremo superior se redondea también en profundidad (forma de gota)
    y la boca tiene el borde biselado, como se ve en la Figura 6;
  * el extremo inferior simula la rotura del orificio de suspensión
    (Figura 7): superficie de fractura irregular, restos del canal del
    orificio y color más oscuro en la fractura.

Sigue sin ser un registro métrico: la profundidad (0,88 del ancho), la
cavidad, el espesor de pared, la orientación del orificio de suspensión y la
decoración son hipótesis o esquemas.

Unidades: mm. Eje z = largo (0 = extremo roto, 55 = boca). Frente = +y.

Uso: python3 tools/modelo_v0_3.py src/perfil_fig1.csv <salida.glb> [salida.stl]
"""
import sys

import manifold3d as m3
import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import interp1d

N_THETA = 160
PASO_Z = 0.25
RELACION = 0.88        # profundidad / ancho (vista del extremo, Figura 6)
REDONDEO_SUP = 3.5     # radio del redondeo superior en profundidad
PARED = 3.5
R_BOCA = 6.0
R_ORIFICIO = 2.25
Z_ORIFICIO = 40.0      # Figura 1: el orificio está a ~15 mm de la boca
R_SURCO = 0.7
COLOR_ARCILLA = np.array([172, 156, 134, 255], np.uint8)  # tomado de las fotos (luz de día)
COLOR_FRACTURA = np.array([58, 56, 56, 255], np.uint8)     # núcleo gris oscuro, Figura 7
rng = np.random.default_rng(254)


class Perfil:
    def __init__(self, csv):
        d = np.loadtxt(csv, delimiter=",", skiprows=1)
        d = d[np.argsort(d[:, 0])]
        z, xl, xr = d[:, 0], d[:, 1], d[:, 2]
        # suaviza el ruido de píxel (sigma ~0,3 mm), sin borrar la forma
        xl, xr = gaussian_filter1d(xl, 6), gaussian_filter1d(xr, 6)
        # el visor mira la cara +y con el eje x del modelo hacia la izquierda de
        # la pantalla: se invierte x para que el frente se vea como la Figura 1
        xl, xr = -xr, -xl
        self.zmax = z.max()
        self._c = interp1d(z, (xl + xr) / 2, fill_value="extrapolate")
        self._a = interp1d(z, np.maximum((xr - xl) / 2, 0.05), fill_value="extrapolate")

    def seccion(self, z, desplaz=0.0):
        c = float(self._c(z))
        a = max(float(self._a(z)) - desplaz, 0.05)
        b = a * RELACION
        # redondeo superior en profundidad
        z0 = self.zmax - REDONDEO_SUP
        if z > z0:
            t = min((z - z0) / REDONDEO_SUP, 1.0)
            b = max(b - REDONDEO_SUP * (1 - np.sqrt(1 - t * t)), 0.05)
        return c, a, b

    def punto(self, z, th, desplaz=0.0):
        c, a, b = self.seccion(z, desplaz)
        return np.array([c + a * np.cos(th), b * np.sin(th), z])


def solido(perfil, z0, z1, desplaz=0.0):
    zs = np.arange(z0, z1 + 1e-9, PASO_Z)
    th = np.linspace(0, 2 * np.pi, N_THETA, endpoint=False)
    v = [perfil.punto(z, t, desplaz) for z in zs for t in th]
    v += [[perfil.seccion(zs[0], desplaz)[0], 0, zs[0]], [perfil.seccion(zs[-1], desplaz)[0], 0, zs[-1]]]
    n, f = N_THETA, []
    for i in range(len(zs) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            f += [[a, a + n, b], [b, a + n, b + n]]
    ci, cf, last = len(v) - 2, len(v) - 1, (len(zs) - 1) * n
    for j in range(n):
        f += [[ci, j, (j + 1) % n], [cf, last + (j + 1) % n, last + j]]
    tm = trimesh.Trimesh(np.array(v), np.array(f), process=True)
    tm.fix_normals()
    return a_manifold(tm)


def a_manifold(tm):
    return m3.Manifold(m3.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                               tri_verts=np.asarray(tm.faces, np.uint32)))


def a_trimesh(man):
    mm = man.to_mesh()
    return trimesh.Trimesh(np.array(mm.vert_properties)[:, :3], np.array(mm.tri_verts), process=True)


# ---------- rotura del extremo inferior ----------
ONDAS = [(rng.uniform(0.25, 0.9), rng.uniform(0, 2 * np.pi), rng.uniform(0, 2 * np.pi),
          rng.uniform(0, 2 * np.pi), amp) for amp in (0.55, 0.4, 0.3, 0.22, 0.15, 0.12)]


def fractura(x, y):
    """Altura (z) de la superficie de fractura: plano oblicuo + irregularidad."""
    z = 3.0 + 0.09 * y + 0.18 * x   # más alta a la izquierda de la Figura 1 (x del modelo > 0)
    for k, ang, f1, f2, amp in ONDAS:
        u = x * np.cos(ang) + y * np.sin(ang)
        z += amp * np.sin(k * 2.2 * u + f1) * np.cos(k * 1.7 * (x - y) + f2)
    return z


def solido_fractura():
    """Sólido cuya cara superior es la fractura; se resta de la pieza."""
    g = np.arange(-14, 14.01, 0.35)
    X, Y = np.meshgrid(g, g)
    Z = fractura(X, Y)
    n = len(g)
    arriba = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
    abajo = np.column_stack([X.ravel(), Y.ravel(), np.full(X.size, -10.0)])
    v = np.vstack([arriba, abajo])
    idx = lambda i, j, capa=0: capa * n * n + i * n + j
    f = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, c, d = idx(i, j), idx(i, j + 1), idx(i + 1, j), idx(i + 1, j + 1)
            f += [[a, b, d], [a, d, c]]
            a, b, c, d = idx(i, j, 1), idx(i, j + 1, 1), idx(i + 1, j, 1), idx(i + 1, j + 1, 1)
            f += [[a, d, b], [a, c, d]]
    borde = [(0, j) for j in range(n)] + [(i, n - 1) for i in range(1, n)] + \
            [(n - 1, j) for j in range(n - 2, -1, -1)] + [(i, 0) for i in range(n - 2, 0, -1)]
    for k in range(len(borde)):
        p, q = borde[k], borde[(k + 1) % len(borde)]
        a, b = idx(*p), idx(*q)
        f += [[a, idx(*p, 1), b], [b, idx(*p, 1), idx(*q, 1)]]
    tm = trimesh.Trimesh(v, np.array(f), process=True)
    tm.fix_normals()
    return a_manifold(tm)


def canal_suspension():
    """Resto del orificio de suspensión: canal transversal cortado por la rotura."""
    return (m3.Manifold.cylinder(30, 1.7, 1.7, 48, center=True)
            .rotate([0, 90, 0]).translate([-1.2, 0, 3.0]))


# ---------- decoración ----------
def surco(perfil, pts):
    esf = [m3.Manifold.sphere(R_SURCO, 16).translate(perfil.punto(z, t)) for z, t in pts]
    tramos = [m3.Manifold.batch_hull([esf[i], esf[i + 1]]) for i in range(len(esf) - 1)]
    return m3.Manifold.batch_boolean(tramos, m3.OpType.Add)


def linea(z0, z1, th, n=40):
    return [(z, th) for z in np.linspace(z0, z1, n)]


def zigzag(z0, z1, th_c, amp, picos):
    pts, zs = [], np.linspace(z0, z1, picos * 2 + 1)
    for k in range(len(zs) - 1):
        ta, tb = (th_c + amp, th_c - amp) if k % 2 == 0 else (th_c - amp, th_c + amp)
        for s in np.linspace(0, 1, 14, endpoint=False):
            pts.append((zs[k] + s * (zs[k + 1] - zs[k]), ta + s * (tb - ta)))
    pts.append((zs[-1], th_c + (amp if len(zs) % 2 == 0 else -amp)))
    return pts


def polilinea(vertices, n=14):
    """Recorre los vértices (z, theta) interpolando n puntos por tramo."""
    pts = []
    for (za, ta), (zb, tb) in zip(vertices, vertices[1:]):
        for s in np.linspace(0, 1, n, endpoint=False):
            pts.append((za + s * (zb - za), ta + s * (tb - ta)))
    pts.append(vertices[-1])
    return pts


def construir(perfil):
    L = perfil.zmax
    cuerpo = solido(perfil, 0.0, L)
    cavidad = solido(perfil, 18.0, 51.5, desplaz=PARED)
    boca = m3.Manifold.cylinder(14, R_BOCA, R_BOCA, 96).translate([perfil.seccion(50)[0], 0, 47])
    bisel = m3.Manifold.cylinder(3.2, R_BOCA, R_BOCA + 2.4, 96).translate([perfil.seccion(53)[0], 0, L - 2.2])
    cx = perfil.seccion(Z_ORIFICIO)[0]
    orificio = (m3.Manifold.cylinder(16, R_ORIFICIO, R_ORIFICIO, 72)
                .rotate([-90, 0, 0]).translate([cx, 0, Z_ORIFICIO]))
    fr, bk = np.pi / 2, -np.pi / 2
    # cara frontal. theta = fr + d cae a la derecha de la Figura 1, fr - d a la izquierda
    der, izq, amp = fr + 0.9, fr - 0.88, 0.5
    # rombo (cabeza): Figura 1, abajo a la derecha, ~16 a 33 mm desde el extremo roto
    r_sup, r_inf, r_med, r_ancho = 33.0, 16.5, 24.5, 0.42
    rombo = [(r_sup, der), (r_med, der + r_ancho), (r_inf, der), (r_med, der - r_ancho), (r_sup, der)]
    # zigzag derecho: baja desde la boca y desemboca en el vértice superior del rombo
    zz_der = [(51.0, der - amp), (46.5, der + amp), (41.5, der - amp), (36.5, der + amp), (r_sup, der)]
    surcos = [
        surco(perfil, linea(15.5, Z_ORIFICIO - 3.3, fr)),                  # línea central frontal
        surco(perfil, polilinea(rombo)),
        surco(perfil, linea(r_inf + 1.2, r_inf + 4.6, der, 12)),           # pequeña línea interior
        surco(perfil, polilinea(zz_der)),
        surco(perfil, zigzag(17, 51, izq, amp, 3)),                       # zigzag izquierdo
        surco(perfil, linea(15.5, 51.5, bk)),                             # cara posterior
        surco(perfil, zigzag(17, 51, bk + 0.95, 0.36, 3)),
        surco(perfil, zigzag(17, 51, bk - 0.95, 0.36, 3)),
    ]
    resta = m3.Manifold.batch_boolean(
        [cavidad, boca, bisel, orificio, solido_fractura(), canal_suspension()] + surcos, m3.OpType.Add)
    return cuerpo - resta


def lineal(rgba):
    """glTF guarda COLOR_0 en espacio lineal: se convierte desde sRGB."""
    c = rgba[:3] / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.append(np.round(c * 255), 255).astype(np.uint8)


def colorear(tm):
    """Oscurece la fractura (Figura 7): vértices sobre la superficie de rotura o el canal."""
    c = tm.vertices
    sobre_fractura = (np.abs(c[:, 2] - fractura(c[:, 0], c[:, 1])) < 0.2) & (c[:, 2] < 5)
    r_canal = np.hypot(c[:, 1], c[:, 2] - 3.0)
    sobre_canal = (np.abs(r_canal - 1.7) < 0.2) & (c[:, 2] < 6)
    oscuro = sobre_fractura | sobre_canal
    colores = np.tile(lineal(COLOR_ARCILLA), (len(tm.vertices), 1))
    colores[oscuro] = lineal(COLOR_FRACTURA)
    tm.visual = trimesh.visual.ColorVisuals(tm, vertex_colors=colores)
    return oscuro.sum()


def main(csv, glb, stl=None):
    perfil = Perfil(csv)
    tm = a_trimesh(construir(perfil))
    n_osc = colorear(tm)
    # glTF: boca arriba (+Y), frente hacia la cámara (+Z), metros
    tm.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [1, 0, 0]))
    tm.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0]))
    tm.apply_translation(-tm.bounds.mean(axis=0))
    ext = tm.extents.copy()
    tm.apply_scale(0.001)
    tm.export(glb, include_normals=True)
    _material_mate(glb)
    print(f"caras={len(tm.faces)} estanco={tm.is_watertight} medidas_mm={ext.round(1)} "
          f"caras_fractura={n_osc}")
    if stl:
        t2 = tm.copy(); t2.apply_scale(1000); t2.export(stl)


def _material_mate(glb):
    """Material de arcilla: sin brillo metálico, rugoso; el color va por vértice."""
    import pygltflib
    g = pygltflib.GLTF2().load(glb)
    mat = pygltflib.Material(name="arcilla", pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
        baseColorFactor=[1, 1, 1, 1], metallicFactor=0.0, roughnessFactor=0.92))
    g.materials = [mat]
    for m in g.meshes:
        for p in m.primitives:
            p.material = 0
    g.save(glb)


if __name__ == "__main__":
    main(*sys.argv[1:])
