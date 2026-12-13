"""Prepara un modelo GLB externo para el visor del sitio.

    python3 tools/preparar_modelo_web.py <entrada.glb> <salida.glb> \
        --eje-largo=-x --frente=+z

Hace solo cambios de presentación, sin tocar la geometría:
  * orienta la pieza con la boca hacia arriba (+Y en glTF) y la cara
    frontal hacia la cámara (+Z), según los ejes indicados del archivo
    original (--eje-largo: hacia dónde apunta la boca; --frente: hacia
    dónde mira la cara del orificio frontal);
  * centra el modelo en el origen;
  * convierte los colores por vértice de sRGB a lineal, que es como los
    espera glTF (sin esto la pieza se ve lavada);
  * agrega un material mate de arcilla (sin material, glTF la dibuja metálica).
"""
import argparse

import numpy as np
import trimesh

EJES = {"x": 0, "y": 1, "z": 2}


def vector(eje):
    v = np.zeros(3)
    v[EJES[eje[1]]] = 1.0 if eje[0] == "+" else -1.0
    return v


def a_lineal(rgb):
    c = rgb / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return np.round(c * 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada"), ap.add_argument("salida")
    ap.add_argument("--eje-largo", default="-x")
    ap.add_argument("--frente", default="+z")
    a = ap.parse_args()

    tm = trimesh.load(a.entrada, force="mesh")
    arriba, frente = vector(a.eje_largo), vector(a.frente)
    derecha = np.cross(arriba, frente)
    # filas: a dónde va cada eje del archivo en el sistema del visor (X der, Y arriba, Z frente)
    R = np.eye(4)
    R[:3, :3] = np.vstack([derecha, arriba, frente])
    tm.apply_transform(R)
    tm.apply_translation(-tm.bounds.mean(axis=0))

    col = tm.visual.vertex_colors.copy()
    col[:, :3] = a_lineal(col[:, :3])
    tm.visual = trimesh.visual.ColorVisuals(tm, vertex_colors=col)
    tm.export(a.salida, include_normals=True)

    import pygltflib
    g = pygltflib.GLTF2().load(a.salida)
    g.materials = [pygltflib.Material(name="arcilla", pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
        baseColorFactor=[1, 1, 1, 1], metallicFactor=0.0, roughnessFactor=0.92))]
    for m in g.meshes:
        for p in m.primitives:
            p.material = 0
    g.save(a.salida)
    print(f"caras={len(tm.faces)} medidas_mm={(tm.extents * 1000).round(1)} (X ancho, Y largo, Z profundidad)")


if __name__ == "__main__":
    main()
