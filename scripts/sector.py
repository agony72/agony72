"""Arma el sector de arranque (boot/agony.img) y dibuja su pieza del perfil.

A la izquierda va lo que el programa pinta de verdad: boot/captura.png es la memoria de video de un PC emulado, cuadro
a cuadro, tomada con scripts/capturar.mjs. Son 40 cuadros, de una flor a la siguiente: como las cinco son iguales, al
repetirlos el lirio da la vuelta completa. A la derecha va el programa entero en hexadecimal.

    python scripts/sector.py [cuadros.bin]

Con una captura nueva renueva también boot/captura.png. Necesita numpy, opencv, pillow y fonttools.
"""

import base64
import io
import sys

import cv2
import numpy as np
from PIL import Image

import ensamblar
from pelicula import mezcla
from piezas import RAIZ, Letra, lienzo

BOOT = RAIZ / "boot"
CUADROS, SEGUNDOS = 40, 2.6
ESCALA, X, Y = 3, 12, 50       # píxeles del SVG por píxel del programa, y esquina del lirio
COLUMNA, CUERPO = 556, 9.6     # dónde empieza el texto y cuánto mide la letra del volcado
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32

TEMAS = {
    "oscuro": {"texto": "#e6edf3", "tenue": "#8b949e", "bytes": "#6e7681", "firma": "#f4575a"},
    "claro": {"texto": "#1f2328", "tenue": "#59636e", "bytes": "#8b949e", "firma": "#cf222e"},
}
# El programa usa cuatro grupos de 64 tonos: pétalo, tallo, estambre y antera.
RAMPAS = [("#1c0a0f", "#7d1622", "#d92833", "#f4575a", "#ff9a92", "#fff1ee"), ("#26301f", "#6b7d62", "#a9ba9a"),
          ("#3a1a20", "#a8505a", "#e79a98", "#ffe0da"), ("#c99a4e", "#f3d08a")]
FRASES = ["a real program, 512 bytes.", "there is no picture inside: the lily", "is math, modeled and spun in 3d",
          "by the boot sector of a disk.", "", "$ qemu-system-i386 agony.img", "", "this is all of it:"]


def guardar(captura):
    """Recorta el lirio de los cuadros de 320 x 200 y los deja en una sola tira."""
    completos = np.fromfile(captura, np.uint8).reshape(CUADROS, 200, 320)
    Image.fromarray(completos[:, 6:, 80:240].reshape(-1, 160)).save(BOOT / "captura.png", optimize=True)


def cuadros():
    tira = np.asarray(Image.open(BOOT / "captura.png"))
    return tira.reshape(CUADROS, -1, tira.shape[1])


def fundir(cuadro):
    """Deshace el pie del tallo con una trama, para que no termine en un corte."""
    filas, columnas = cuadro.shape
    trama = np.tile(BAYER, (filas // 4 + 1, columnas // 4 + 1))[:filas, :columnas]
    return trama < (filas - np.arange(filas)[:, None]) / 22, trama


def oscuro(cuadro):
    tabla = np.array([[int(tono[i:i + 2], 16) for i in (1, 3, 5)] + [255]
                      for rampa in RAMPAS for tono in (mezcla(rampa, luz / 63) for luz in range(64))], np.uint8)
    salida = tabla[cuadro]
    salida[(cuadro == 0) | ~fundir(cuadro)[0]] = 0
    return salida


def claro(cuadro):
    """Tinta de manga a un bit: contorno y sombras en negro con trama, y solo los estambres en rojo."""
    luz, grupo = (cuadro & 63) / 63, cuadro >> 6
    cuerpo = (cuadro > 0) & (grupo < 2)
    base = np.where(cuerpo, luz, 0).astype(np.float32)
    filo = base - cv2.morphologyEx(base, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > .10
    silueta = cuerpo & (cv2.erode(cuerpo.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0)
    visible, trama = fundir(cuadro)
    sombra = np.where(grupo == 1, 1.25 - luz * 1.5, .98 - luz * 1.35)
    tinta = cuerpo & (filo | silueta | (sombra > trama))
    salida = np.zeros((*cuadro.shape, 4), np.uint8)
    salida[cuerpo] = (255, 255, 255, 255)
    salida[tinta] = (13, 15, 18, 255)
    salida[grupo == 2] = (207, 34, 46, 255)
    salida[grupo == 3] = (164, 14, 38, 255)
    salida[~visible] = 0
    return salida


def pelicula(tema):
    tira = Image.fromarray(np.concatenate([globals()[tema](cuadro) for cuadro in cuadros()]), "RGBA")
    ancho, alto = tira.size
    salida = io.BytesIO()
    tira.quantize(256, method=Image.Quantize.FASTOCTREE).save(salida, "PNG", optimize=True)
    datos = base64.b64encode(salida.getvalue()).decode()
    ancho, largo, alto = ancho * ESCALA, alto * ESCALA, alto * ESCALA // CUADROS
    return alto, f"""<style>.gira{{animation:girar {SEGUNDOS}s steps({CUADROS}) infinite}}
@keyframes girar{{to{{transform:translateY(-{largo}px)}}}}
@media (prefers-reduced-motion:reduce){{.gira{{animation:none}}}}</style>
<svg x="{X}" y="{Y}" width="{ancho}" height="{alto}"><image class="gira" width="{ancho}" height="{largo}" style="image-rendering:pixelated" href="data:image/png;base64,{datos}"/></svg>"""


def ficha(imagen, fuerte, normal, color):
    """Título, explicación y las 32 líneas del programa. Cada cifra se define una vez y se repite con <use>."""
    y = Y + 34
    salida = f'<path fill="{color["texto"]}" d="{fuerte.trazo("agony.img", COLUMNA, y, 17)}"/>\n'
    frases = "".join(normal.trazo(frase, COLUMNA, y + 26 + i * 18, 12.4) for i, frase in enumerate(FRASES))
    salida += f'<path fill="{color["tenue"]}" d="{frases}"/>\n<defs>'
    salida += "".join(f'<path id="h{cifra}" d="{normal.trazo(cifra, 0, 0, CUERPO)}"/>' for cifra in "0123456789abcdef")
    arriba, usos = y + 26 + len(FRASES) * 18 + 4, {"bytes": "", "firma": ""}
    for lugar, cifra in enumerate(imagen.hex()):
        fila, columna = divmod(lugar, 32)
        x = COLUMNA + columna * 5.7 + columna // 2 * 5.6
        usos["firma" if lugar >= 1020 else "bytes"] += f'<use href="#h{cifra}" x="{x:.1f}" y="{arriba + fila * 11.4:.1f}"/>'
    return salida + "</defs>\n" + "\n".join(f'<g fill="{color[clase]}">{trazos}</g>' for clase, trazos in usos.items())


def main():
    imagen = ensamblar.sector()[0]
    (BOOT / "agony.img").write_bytes(imagen)
    if len(sys.argv) > 1:
        guardar(sys.argv[1])
    fuerte, normal = Letra(700), Letra(400)
    for tema, color in TEMAS.items():
        alto, lirio = pelicula(tema)
        destino = RAIZ / "assets" / f"sector-{tema}.svg"
        etiqueta = "a red spider lily spinning in 3d, rendered by a 512-byte boot sector, next to its full hex dump"
        destino.write_text(lienzo(Y + alto + 10, etiqueta, lirio + "\n" + ficha(imagen, fuerte, normal, color)),
                           encoding="utf-8", newline="\n")
        print(destino.name, f"{destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
