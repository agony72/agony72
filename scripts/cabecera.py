"""Genera los lirios animados del perfil: la cabecera con el título y el lirio solo junto a las estadísticas.

Cada uno sale transparente en versión oscura y clara. Se ejecuta a mano y tarda cerca de un minuto; necesita
numpy, opencv, pillow, matplotlib (por la fuente STIX), fonttools y brotli:

    python scripts/cabecera.py
"""

import pathlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

import digitos
import lirios
from titulo import Titulo

RAIZ = pathlib.Path(__file__).resolve().parent.parent
CUADROS, SEGUNDOS = 80, 7

# Cada planta: semilla, x, y, radio, pie del tallo, profundidad, estambres por flor, brisa, densidad y comba.
# La densidad va de 1 (llena) a casi 0 (apenas polvo de cifras).
ESCENAS = {
    "header": (1100, 576, [
        (1, 818, 300, 160, (766, 584), 0, 5, 1, 1, .2),
        (4, 1088, 548, 108, (1050, 820), 300, 4, .8, .72, .2),
        (3, 112, 520, 88, (52, 720), 200, 5, .9, .9, .2),
        (2, 338, 470, 44, (322, 584), -200, 3, .8, .5, .4),
        (5, 512, 436, 38, (548, 584), -300, 3, .7, .3, .5),
    ]),
    "lirio": (375, 468, [
        (10, 186, 212, 90, (122, 476), 0, 5, 1, 1, .1),
        (5, 318, 392, 25, (306, 476), -200, 3, .8, .38, .3),
    ]),
}
# Texto, x, línea base, cuerpo, aire entre letras y profundidad: la «y» queda metida entre los estambres.
TITULO = ("agony", 24, 300, 282, -5, 40)


@lru_cache
def escena(nombre):
    ancho, alto, campo = ESCENAS[nombre]
    escala = (digitos.SX / digitos.CELDA[0], digitos.SY / digitos.CELDA[1])
    cuerpos = [lirios.Planta(*datos) for datos in campo]
    if nombre == "header":
        cuerpos.append(Titulo(*TITULO, ancho, alto, escala))
    return lirios.Escena(cuerpos, ancho, alto, escala)


def dibujar(pedido):
    nombre, indice = pedido
    return escena(nombre).cuadro(indice / CUADROS)


def renderizar(nombre):
    with ProcessPoolExecutor(8) as grupo:
        return list(grupo.map(dibujar, [(nombre, i) for i in range(CUADROS)], chunksize=5))


def main():
    for nombre in ESCENAS:
        imagenes = renderizar(nombre)
        for tema in digitos.RAMPAS:
            etiqueta = "agony" if nombre == "header" else "red spider lily"
            destino = RAIZ / "assets" / f"{nombre}-{tema}.svg"
            destino.write_text(digitos.animar(imagenes, SEGUNDOS, tema, etiqueta), encoding="utf-8", newline="\n")
            print(destino.name, f"{destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
