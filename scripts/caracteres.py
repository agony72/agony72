"""Convierte un cuadro de `lirios.Escena` en una rejilla de caracteres de colores.

Cada celda compara lo que tiene debajo con la forma de cada carácter y se queda con el más parecido: por eso los
filamentos salen con / | \\ _ y los pétalos con caracteres densos que siguen sus pliegues.
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from lirios import ANTERA, FILAMENTO, PETALO, REVERSO, TALLO

CELDA = (5, 9)  # tamaño de la celda en el lienzo
SX, SY = 6, 10  # subpíxeles por celda

DENSOS = " .`'\",:;-~_^!|/\\()<>+=*?icvtfjrxzsoeauXYSZUOL7JCTIFPV%8&#@MWB$0Q"
LINEAS = "|/\\_-¯"

# Paleta: índice de color -> tono. El fondo de la celda usa la misma tinta, apagada.
COLORES = {
    "a": "#5e0615", "b": "#8c0a1c", "c": "#bd0f1f", "d": "#ec1c24", "e": "#ff4b41", "f": "#ff9a8c",
    "g": "#6b0528", "h": "#a00b38",
    "i": "#8a1f2b", "j": "#d8424d", "k": "#ff8f86",
    "l": "#b87a28", "m": "#f0b24a",
    "n": "#46531a", "o": "#76872c", "p": "#a9b84e",
    "q": "#5a1018",
}
FONDOS = {"A": "#170206", "B": "#2e0409", "C": "#52070e", "D": "#7c0a13", "E": "#1c2009"}


class Tipo:
    def __init__(self, ruta, juego, peso=700):
        fuente = ImageFont.truetype(ruta, 100)
        try:
            fuente.set_variation_by_axes([peso])
        except OSError:
            pass
        avance = fuente.getlength("M")
        alto = avance / CELDA[0] * CELDA[1]
        formas = []
        for letra in juego:
            lienzo = Image.new("L", (round(avance), round(alto)))
            ImageDraw.Draw(lienzo).text((0, alto * .77), letra, font=fuente, fill=255, anchor="ls")
            forma = np.asarray(lienzo.resize((SX * 4, SY * 4), Image.BOX), np.float32) / 255
            forma = cv2.GaussianBlur(forma, (0, 0), 2.6)
            formas.append(cv2.resize(forma, (SX, SY), interpolation=cv2.INTER_AREA).ravel())
        self.juego, self.formas = juego, np.array(formas)


def celdas(imagen):
    filas, columnas = imagen.shape[0] // SY, imagen.shape[1] // SX
    return imagen.reshape(filas, SY, columnas, SX).swapaxes(1, 2).reshape(filas, columnas, SY * SX)


class Conversor:
    def __init__(self, fuente):
        self.densos = Tipo(fuente, DENSOS)
        self.previo = None

    def elegir(self, parche, tipo, previo, inercia):
        """Carácter más parecido; el del cuadro anterior se conserva si casi empata, para que no parpadee."""
        error = (tipo.formas ** 2).sum(1)[None] - 2 * parche @ tipo.formas.T
        if previo is not None:
            filas = np.nonzero(previo >= 0)[0]
            error[filas, previo[filas]] -= inercia
        return error.argmin(1)

    def convertir(self, tono, material, rumbo):
        crudo = celdas(tono)
        tono = cv2.morphologyEx(tono, cv2.MORPH_CLOSE, np.ones((2, 2), np.uint8))
        petalo = np.isin(material, (PETALO, REVERSO))
        partes = {n: celdas((material == n).astype(np.float32)) for n in (PETALO, REVERSO, FILAMENTO, ANTERA, TALLO)}
        cuanto = {n: p.mean(-1) for n, p in partes.items()}
        filas, columnas = cuanto[PETALO].shape
        tonos = celdas(tono)
        cuerpo = cuanto[PETALO] + cuanto[REVERSO]
        cubierto = cuerpo + cuanto[TALLO]
        medio = tonos.sum(-1) / ((tonos > 0).sum(-1) + 1e-6)

        letras = np.full((filas, columnas), " ")
        tintas = np.full((filas, columnas), " ")
        fondos = np.full((filas, columnas), " ")
        codigos = np.full((filas, columnas), -1)
        antes = self.previo

        def aplicar(mascara, tipo, parche, inercia, base):
            if not mascara.any():
                return
            previo = None
            if antes is not None:
                previo = antes[mascara] - base
                previo[(previo < 0) | (previo >= len(tipo.juego))] = -1
            elegido = self.elegir(parche[mascara], tipo, previo, inercia)
            letras[mascara] = np.array(list(tipo.juego))[elegido]
            codigos[mascara] = elegido + base

        # Pétalos y tallos: la forma sale del tono, con el contraste local realzado.
        solido = cubierto > .16
        realce = np.clip(tonos + .9 * (tonos - medio[..., None]) * (tonos > 0), 0, 1.25)
        aplicar(solido, self.densos, realce * .62, .28, 0)
        nivel = np.clip(medio, 0, 1)
        frente = solido & (cuanto[PETALO] >= cuanto[REVERSO]) & (cuerpo >= cuanto[TALLO])
        reves = solido & (cuanto[PETALO] < cuanto[REVERSO]) & (cuerpo >= cuanto[TALLO])
        verde = solido & (cuerpo < cuanto[TALLO])
        for mascara, cortes, claves in ((frente, (.20, .34, .50, .66, .80), "abcdef"), (reves, (.26,), "gh"),
                                        (verde, (.52, .76), "nop")):
            tintas[mascara] = np.array(list(claves))[np.digitize(nivel[mascara], cortes)]
        lleno = cuerpo > .55
        fondos[lleno] = np.array(list("ABCD"))[np.digitize(nivel[lleno], (.26, .46, .66))]
        fondos[(cuanto[TALLO] > .5)] = "E"

        # Filamentos: solo el trazo, con caracteres de línea.
        peso = partes[FILAMENTO]
        doble = celdas(rumbo) * 2
        angulo = np.degrees(np.arctan2((np.sin(doble) * peso).sum(-1), (np.cos(doble) * peso).sum(-1)) / 2)
        alto = (peso * np.repeat(np.arange(SY), SX)).sum(-1) / (peso.sum(-1) + 1e-6) / (SY - 1)
        tendido = np.array(list("¯-_"))[np.digitize(alto, (.30, .66))]
        trazo = np.where(np.abs(angulo) > 74, "|", np.where(np.abs(angulo) < 34, tendido, np.where(angulo > 0, "/", "\\")))
        # Una línea que roza dos celdas vecinas se dibuja solo en la que más ocupa.
        c = np.pad(cuanto[FILAMENTO], 1)
        lados, pisos = np.maximum(c[1:-1, :-2], c[1:-1, 2:] - 1e-4), np.maximum(c[:-2, 1:-1], c[2:, 1:-1] - 1e-4)
        rival = np.where(np.abs(angulo) > 50, lados, np.where(np.abs(angulo) < 34, pisos, 0))
        hilo = (cuanto[FILAMENTO] > .03) & (cuanto[FILAMENTO] > rival) & (cuanto[ANTERA] == 0)
        letras[hilo] = trazo[hilo]
        codigos[hilo] = -1
        brillo_hilo = (crudo * partes[FILAMENTO]).sum(-1) / (partes[FILAMENTO].sum(-1) + 1e-6)
        tintas[hilo] = np.array(list("ijk"))[np.digitize(brillo_hilo[hilo], (.58, .82))]

        grano = cuanto[ANTERA] > 0
        brillo_grano = (crudo * partes[ANTERA]).sum(-1) / (partes[ANTERA].sum(-1) + 1e-6)
        cerca = np.digitize(brillo_grano[grano], (.55,))
        letras[grano], tintas[grano] = np.array(list("o@"))[cerca], np.array(list("lm"))[cerca]
        codigos[grano] = -1

        letras[tintas == " "] = " "
        tintas[letras == " "] = " "
        self.previo = codigos
        return letras, tintas, fondos


def vista(letras, tintas, fondos, fuente, celda=CELDA, zoom=2, marco=.5):
    """Vista previa en PNG, solo para revisar."""
    filas, columnas = letras.shape
    w, h = celda[0] * zoom, celda[1] * zoom
    lienzo = Image.new("RGB", (round(columnas * w), round(filas * h)), "#000")
    lapiz = ImageDraw.Draw(lienzo)
    letra = ImageFont.truetype(fuente, 100)
    letra = ImageFont.truetype(fuente, w / letra.getlength("M") * 100)
    try:
        letra.set_variation_by_axes([700])
    except OSError:
        pass
    for f in range(filas):
        for c in range(columnas):
            if fondos[f, c] != " ":
                lapiz.rectangle((c * w + marco, f * h + marco, (c + 1) * w - marco - 1, (f + 1) * h - marco - 1), fill=FONDOS[fondos[f, c]])
            if letras[f, c] != " ":
                lapiz.text((c * w, f * h + h * .77), letras[f, c], font=letra, fill=COLORES[tintas[f, c]], anchor="ls")
    return lienzo
