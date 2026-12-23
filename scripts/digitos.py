"""Modo oscuro: dibuja un render de `lirios.Escena` con dígitos y lo anima en un SVG.

La rejilla es fija y repite siempre la misma secuencia de cifras: lo que cambia con la luz es el tamaño y el
tono de cada una, así el brillo se monta sobre sí mismo y la sombra queda en polvo. Como las cifras no saltan,
el vaivén se ve suave. Hay un carácter por combinación de cifra, nivel y material.
"""

import pathlib
from functools import lru_cache

import matplotlib
import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

import pelicula
from lirios import ANTERA, FILAMENTO, LETRA, PETALO, REVERSO, TALLO

STIX = pathlib.Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "STIXGeneralItalic.ttf"
SECUENCIA = "".join(str(n) for n in range(1000, 0, -7))  # 1000, 993, 986...
CELDA = (5, 6)     # tamaño de la celda en el lienzo
SX, SY = 4, 5      # subpíxeles del render por celda
NIVELES = 14
CHICO, GRANDE = 3.0, 14.0  # cuerpo de letra del nivel más oscuro y del más claro
PRIMER_CODIGO = 0x4E00     # bloque de un solo alfabeto: el navegador trata cada fila como un tramo

# De la sombra al brillo, por material.
RAMPAS = {
    "P": ("#541720", "#9a1d2a", "#d92833", "#ee3d42", "#fb6d69", "#ffc9c2"),
    "R": ("#3a1320", "#6d1830", "#9c2440", "#c84a60"),
    "F": ("#5c2a30", "#a8505a", "#e79a98", "#ffe0da"),
    "A": ("#7a5a30", "#c99a4e", "#f3d08a"),
    "T": ("#3d4a3c", "#6b7d62", "#a9ba9a"),
    "L": ("#7d1622", "#b8212d", "#e2333b", "#f4575a", "#ff9a92", "#ffe3de"),
}


def celdas(imagen):
    filas, columnas = imagen.shape[0] // SY, imagen.shape[1] // SX
    return imagen.reshape(filas, SY, columnas, SX).swapaxes(1, 2).reshape(filas, columnas, SY * SX)


@lru_cache
def azar_fijo(filas, columnas):
    return np.random.default_rng(11).random((filas, columnas)).astype(np.float32)


@lru_cache
def orillas(filas, columnas):
    """Las cifras se achican hasta desaparecer hacia los bordes: el lirio se deshace en vez de cortarse."""
    f, c = np.arange(filas)[:, None], np.arange(columnas)[None, :]
    lados = np.minimum(c, columnas - 1 - c) / 9
    return np.clip(np.minimum(np.minimum(lados, f / 7), (filas - 1 - f) / 13), 0, 1).astype(np.float32) ** .8


class Conversor:
    """Pasa cada cuadro a (nivel, material) por celda, con memoria del anterior para que no tirite."""

    def __init__(self):
        self.previo = None

    def convertir(self, tono, material, densidad, contorno):
        partes = {m: celdas((material == m).astype(np.float32)) for m in (PETALO, REVERSO, FILAMENTO, ANTERA, TALLO, LETRA)}
        cuanto = {m: p.sum(-1) for m, p in partes.items()}
        tonos = celdas(tono)
        luz = np.zeros(cuanto[PETALO].shape, np.float32)
        clase = np.full(luz.shape, " ")

        cuerpo = cuanto[PETALO] + cuanto[REVERSO]
        solido = tonos * (partes[PETALO] + partes[REVERSO])
        medio = solido.sum(-1) / (SX * SY)
        # Curva con contraste: las sombras se hunden y los filos saltan.
        petalo = np.clip(medio * 1.30 - .03, 0, 1) ** 1.34
        hay = cuerpo > 2
        luz[hay], clase[hay] = petalo[hay], np.where(cuanto[PETALO] >= cuanto[REVERSO], "P", "R")[hay]

        tallo = (tonos * partes[TALLO]).sum(-1) / (SX * SY)
        hay = (cuanto[TALLO] > 2) & (cuanto[TALLO] > cuerpo)
        luz[hay], clase[hay] = np.clip(tallo * .95, 0, .7)[hay], "T"

        letra = (tonos * partes[LETRA]).sum(-1) / (SX * SY)
        hay = (cuanto[LETRA] > 5) & (cuanto[LETRA] >= cuerpo)
        luz[hay], clase[hay] = np.clip(.10 + letra * .92, 0, 1)[hay], "L"

        hilo = (tonos * partes[FILAMENTO]).sum(-1) / 4.2
        hay = (cuanto[FILAMENTO] >= 1) & (cuanto[FILAMENTO] + 2 * (cuerpo < 3) >= 3)
        luz[hay], clase[hay] = np.clip(hilo * .46 + .04, 0, .56)[hay], "F"
        grano = (tonos * partes[ANTERA]).sum(-1) / (SX * SY)
        hay = cuanto[ANTERA] > 5
        luz[hay], clase[hay] = np.clip(.30 + .62 * grano, 0, 1)[hay], "A"

        # Plantas ralas: pierden cifras al azar y se dibujan más menudas.
        rala = celdas(densidad).max(-1)
        borde = orillas(*luz.shape)
        luz = luz * (.55 + .45 * rala) * borde
        clase[azar_fijo(*luz.shape) > (.25 + .75 * rala ** .8) * np.minimum(1, .15 + borde * 1.6)] = " "

        nivel = luz * (NIVELES - 1)
        if self.previo is not None:
            quieto = np.abs(nivel - self.previo) < .62
            nivel = np.where(quieto, self.previo, nivel)
        self.previo = np.rint(nivel)
        return self.previo.astype(int), clase


def escribir(nivel, clase, codigos):
    """Una fila de texto por línea; cada celda es el código de su (cifra, nivel, material)."""
    columnas = nivel.shape[1]
    return ["".join(" " if clase[f, c] == " " else chr(PRIMER_CODIGO + codigos.setdefault(
        (SECUENCIA[(c + f * columnas) % len(SECUENCIA)], int(nivel[f, c]), str(clase[f, c])), len(codigos)))
        for c in range(columnas)) for f in range(nivel.shape[0])]


def formas(claves):
    """Contorno de cada (cifra, nivel), centrado en su celda."""
    origen = TTFont(STIX)
    glifos, mapa = origen.getGlyphSet(), origen.getBestCmap()
    em, salida = origen["head"].unitsPerEm, {}
    for cifra, nivel in sorted(claves):
        glifo = glifos[mapa[ord(cifra)]]
        caja = BoundsPen(glifos)
        glifo.draw(caja)
        cuerpo = (CHICO + (GRANDE - CHICO) * (nivel / (NIVELES - 1)) ** .9) * 100 / em
        x = CELDA[0] * 50 - (caja.bounds[0] + caja.bounds[2]) / 2 * cuerpo
        y = (400 - CELDA[1] * 50) - (caja.bounds[1] + caja.bounds[3]) / 2 * cuerpo
        pluma = TTGlyphPen(None)
        glifo.draw(TransformPen(Cu2QuPen(pluma, 3), (cuerpo, 0, 0, cuerpo, x, y)))
        salida[f"d{cifra}n{nivel}"] = pluma.glyph()
    return salida


def animar(imagenes, segundos, etiqueta):
    conversor, codigos = Conversor(), {}
    for imagen in imagenes[-6:]:  # calienta la memoria para que el bucle cierre sin salto
        conversor.convertir(*imagen)
    cuadros = [escribir(*conversor.convertir(*imagen), codigos) for imagen in imagenes]
    caracteres = {PRIMER_CODIGO + indice: (f"d{cifra}n{nivel}", pelicula.mezcla(RAMPAS[material], nivel / (NIVELES - 1)))
                  for (cifra, nivel, material), indice in codigos.items()}
    fuente = pelicula.fuente_a_color(CELDA, formas({(c, n) for c, n, m in codigos}), caracteres)
    return pelicula.montar(cuadros, CELDA, fuente, segundos, etiqueta)
