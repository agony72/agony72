"""Modo claro: el mismo render pasado a tinta de manga, con contorno negro y trama de puntos.

Al revés que en el modo oscuro, aquí lo que se dibuja es la sombra: la luz es el papel. Los puntos van al tresbolillo,
como una trama impresa, y el único color es el rojo de los estambres.
"""

import numpy as np
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

import pelicula
from lirios import ANTERA, FILAMENTO, LETRA, PETALO, REVERSO, TALLO

CELDA = (4, 4)
SX, SY = 4, 4      # subpíxeles del render por celda
NIVELES = 10
RADIOS = np.linspace(.42, 2.75, NIVELES)
COLORES = {"K": "#0d0f12", "F": "#cf222e", "A": "#a40e26"}
LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def celdas(imagen):
    """Agrupa los subpíxeles por celda; las filas impares se leen corridas media celda, igual que se dibujan."""
    filas, columnas = imagen.shape[0] // SY, imagen.shape[1] // SX
    imagen = imagen[:filas * SY, :columnas * SX]
    salida = imagen.reshape(filas, SY, columnas, SX).swapaxes(1, 2).reshape(filas, columnas, SY * SX).copy()
    corrida = np.roll(imagen, -SX // 2, 1).reshape(filas, SY, columnas, SX).swapaxes(1, 2).reshape(filas, columnas, SY * SX)
    salida[1::2] = corrida[1::2]
    return salida


def orillas(filas, columnas):
    """El dibujo se deshace hacia los bordes en vez de cortarse."""
    f, c = np.arange(filas)[:, None], np.arange(columnas)[None, :]
    lados = np.minimum(c, columnas - 1 - c) / 11
    return np.clip(np.minimum(np.minimum(lados, f / 10), (filas - 1 - f) / 19), 0, 1) ** .8


class Conversor:
    def __init__(self):
        self.previo = None

    def convertir(self, tono, material, densidad, contorno):
        # Cuánta tinta lleva cada subpíxel según su material.
        sombra = np.zeros(tono.shape, np.float32)
        petalo, reverso = material == PETALO, material == REVERSO
        sombra[petalo] = np.clip(.98 - 1.30 * tono[petalo], 0, 1) ** 1.15
        sombra[reverso] = np.clip(1.00 - 1.0 * tono[reverso], .25, 1)
        tallo, letra = material == TALLO, material == LETRA
        sombra[tallo] = np.clip(1.10 - 1.35 * tono[tallo], .08, 1)
        sombra[letra] = np.clip(1.30 - 1.05 * tono[letra], .16, 1)
        sombra[contorno] = 1
        lejos = np.where(material > 0, .35 + .65 * densidad, 1)
        tinta = celdas(sombra * lejos).mean(-1)
        linea = celdas((contorno * lejos).astype(np.float32)).sum(-1)
        tinta = np.maximum(tinta, np.clip(linea / 7, 0, .92))

        hilo, grano = celdas((material == FILAMENTO) * lejos).sum(-1), celdas((material == ANTERA) * lejos).sum(-1)
        clase = np.where(grano > 4, "A", np.where(hilo >= 2, "F", "K"))
        tinta = np.where(clase == "A", np.clip(grano / 13, .3, 1), np.where(clase == "F", np.clip(hilo / 9, .2, .62), tinta))
        tinta = tinta * orillas(*tinta.shape)

        nivel = np.where(tinta < .05, -1, tinta * NIVELES - .5)
        if self.previo is not None:
            nivel = np.where(np.abs(nivel - self.previo) < .62, self.previo, nivel)
        self.previo = np.rint(np.clip(nivel, -1, NIVELES - 1))
        return self.previo.astype(int), clase


def punto(radio):
    """Círculo de cuatro curvas, centrado en la celda."""
    x, y, r = CELDA[0] * 50, 400 - CELDA[1] * 50, radio * 100
    k, pluma = r * .5523, TTGlyphPen(None)
    trazo = Cu2QuPen(pluma, 4)
    trazo.moveTo((x + r, y))
    trazo.curveTo((x + r, y - k), (x + k, y - r), (x, y - r))
    trazo.curveTo((x - k, y - r), (x - r, y - k), (x - r, y))
    trazo.curveTo((x - r, y + k), (x - k, y + r), (x, y + r))
    trazo.curveTo((x + k, y + r), (x + r, y + k), (x + r, y))
    trazo.closePath()
    return pluma.glyph()


def animar(imagenes, segundos, etiqueta):
    conversor = Conversor()
    for imagen in imagenes[-6:]:
        conversor.convertir(*imagen)
    signos = {(clase, nivel): LETRAS[i * NIVELES + nivel] for i, clase in enumerate(COLORES) for nivel in range(NIVELES)}
    cuadros = []
    for imagen in imagenes:
        nivel, clase = conversor.convertir(*imagen)
        tabla = np.full(nivel.shape, " ")
        for (cual, cuanto), signo in signos.items():
            tabla[(clase == cual) & (nivel == cuanto)] = signo
        cuadros.append(["".join(fila) for fila in tabla])
    fuente = pelicula.fuente_a_color(CELDA, {f"p{n}": punto(r) for n, r in enumerate(RADIOS)},
                                     {ord(signo): (f"p{nivel}", COLORES[clase]) for (clase, nivel), signo in signos.items()})
    return pelicula.montar(cuadros, CELDA, fuente, segundos, etiqueta, corrida=CELDA[0] // 2)
