"""El título «agony» como un cuerpo más de la escena: letra gótica tallada en bisel, en el mismo espacio de los lirios.

Al compartir búfer de profundidad y rejilla de cifras con las flores, los pétalos y estambres de adelante la tapan,
los de atrás quedan detrás de ella y recibe la misma luz.
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from lirios import LETRA, LUZ

FUENTE = "C:/Windows/Fonts/OLDENGL.TTF"
FINO = 4      # subpíxeles por unidad del lienzo al tallar la letra
GRUESO = 1.8  # engorde del trazo: los perfiles finos de la gótica no llegan a una cifra de ancho


class Titulo:
    """`x`, `base` y `cuerpo` van en unidades del lienzo; `aire` separa las letras y `z` las ubica entre las flores."""

    densidad = 1.0

    def __init__(self, texto, x, base, cuerpo, aire, z, ancho, alto, escala):
        fuente = ImageFont.truetype(FUENTE, cuerpo * FINO)
        lienzo = Image.new("L", (ancho * FINO, alto * FINO), 0)
        pluma, cursor = ImageDraw.Draw(lienzo), x * FINO
        for letra in texto:
            pluma.text((cursor, base * FINO), letra, 255, fuente, anchor="ls", stroke_width=round(GRUESO * FINO))
            cursor += fuente.getlength(letra) + aire * FINO
        self.fin = cursor / FINO
        mascara = np.asarray(lienzo)
        tono = self.tallar(mascara, base, cuerpo)

        tamano = (round(ancho * escala[0]), round(alto * escala[1]))
        cubre = cv2.resize((mascara > 127).astype(np.float32), tamano, interpolation=cv2.INTER_AREA)
        tono = cv2.resize(tono * (mascara > 127), tamano, interpolation=cv2.INTER_AREA) / np.maximum(cubre, 1e-3)
        fila, columna = np.nonzero(cubre > .45)
        self.nube = ((columna + .5) / escala[0], (fila + .5) / escala[1], np.full(len(fila), float(z)),
                     np.clip(tono[fila, columna], .05, 1), np.full(len(fila), LETRA))

    @staticmethod
    def tallar(mascara, base, cuerpo):
        """Bisel a dos aguas: cada trazo sube hasta su eje, con una cara a la luz y la otra en sombra."""
        lejos = cv2.distanceTransform((mascara > 127).astype(np.uint8), cv2.DIST_L2, 5) / FINO
        altura = cv2.GaussianBlur(np.minimum(lejos, cuerpo * .045), (0, 0), FINO * 1.1)
        caida_y, caida_x = np.gradient(altura * FINO)
        normal = np.stack([-caida_x, caida_y, np.full_like(caida_x, .62)], -1)
        normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
        luz = np.clip(normal @ LUZ, 0, 1)
        filas = np.arange(mascara.shape[0])[:, None] / FINO
        cielo = np.clip((base + cuerpo * .22 - filas) / (cuerpo * .85), 0, 1)  # más luz arriba, como en los pétalos
        filo = np.clip(1 - lejos / 1.6, 0, 1)
        return ((.40 + .62 * luz) * (.46 + .66 * cielo) + .14 * filo).astype(np.float32)

    def puntos(self, t):
        return self.nube
