"""Dibuja un render de `lirios.Escena` con dígitos y lo anima en un SVG.

La rejilla es fija y repite siempre la misma secuencia de cifras: lo que cambia con la luz es el tamaño y el
tono de cada una, así el brillo se monta sobre sí mismo y la sombra queda en polvo. Como las cifras no saltan,
el vaivén se ve suave. Todo va en una fuente a color (COLR) hecha a medida, con un glifo por combinación de
cifra, nivel y material, y los cuadros se apilan en una tira que recorre una sola animación CSS.
"""

import base64
import io
import pathlib
from functools import lru_cache

import matplotlib
import numpy as np
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from lirios import ANTERA, FILAMENTO, LETRA, PETALO, REVERSO, TALLO

STIX = pathlib.Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "STIXGeneralItalic.ttf"
SECUENCIA = "".join(str(n) for n in range(1000, 0, -7))  # 1000, 993, 986...
CELDA = (5, 6)     # tamaño de la celda en el lienzo
SX, SY = 4, 5      # subpíxeles del render por celda
NIVELES = 14
CHICO, GRANDE = 3.0, 14.0  # cuerpo de letra del nivel más oscuro y del más claro
FRANJA = 24                # filas por bloque de texto: así la misma zona del cuadro anterior cabe en la ventana de gzip
RESPIRO = 3                # filas vacías entre cuadros, para que un dígito grande no asome en el vecino
PRIMER_CODIGO = 0x4E00     # bloque de un solo alfabeto: el navegador trata cada fila como un tramo

# De la sombra al brillo, para el tema oscuro y el claro de GitHub.
RAMPAS = {
    "oscuro": {
        "P": ("#541720", "#9a1d2a", "#d92833", "#ee3d42", "#fb6d69", "#ffc9c2"),
        "R": ("#3a1320", "#6d1830", "#9c2440", "#c84a60"),
        "F": ("#5c2a30", "#a8505a", "#e79a98", "#ffe0da"),
        "A": ("#7a5a30", "#c99a4e", "#f3d08a"),
        "T": ("#3d4a3c", "#6b7d62", "#a9ba9a"),
        "L": ("#7d1622", "#b8212d", "#e2333b", "#f4575a", "#ff9a92", "#ffe3de"),
    },
    "claro": {
        "P": ("#d9a9ab", "#d47a7e", "#cf4a50", "#c4222c", "#a90f1c", "#860814"),
        "R": ("#cfaab4", "#b97586", "#9c4058", "#7a1f38"),
        "F": ("#d8b4b4", "#c07478", "#9c3a42", "#7d1a24"),
        "A": ("#d6bd92", "#b98a3e", "#8f6216"),
        "T": ("#bcc6b6", "#8a9a80", "#56684c"),
        "L": ("#d98a8d", "#cf5a60", "#c2303a", "#a5131f", "#860814", "#5c040c"),
    },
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

    def convertir(self, tono, material, densidad):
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


def rejilla_a_filas(nivel, clase, codigos, desplazada, desde):
    """Una franja del cuadro, con una línea por fila; cada celda es el código de su (cifra, nivel, material)."""
    salida = ""
    for f in range(desde, min(desde + FRANJA, nivel.shape[0])):
        usadas = np.nonzero(clase[f] != " ")[0]
        if not len(usadas):
            continue
        texto = ""
        for c in range(usadas[0], usadas[-1] + 1):
            if clase[f, c] == " ":
                texto += " "
            else:
                clave = (SECUENCIA[(c + f * nivel.shape[1]) % len(SECUENCIA)], int(nivel[f, c]), str(clase[f, c]))
                texto += chr(PRIMER_CODIGO + codigos.setdefault(clave, len(codigos)))
        salida += f'<tspan x="{usadas[0] * CELDA[0]}" y="{(f + desplazada) * CELDA[1] + 4}">{texto}</tspan>'
    return f"<text>{salida}</text>" if salida else ""


def tinta(rampa, nivel):
    lugar = nivel / (NIVELES - 1) * (len(rampa) - 1)
    a, b = rampa[int(lugar)], rampa[min(int(lugar) + 1, len(rampa) - 1)]
    mezcla = lugar - int(lugar)
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - mezcla) + int(b[i:i + 2], 16) * mezcla):02x}" for i in (1, 3, 5))


def fuente_a_color(codigos, tema):
    """Fuente de 100 unidades por píxel; cada glifo va centrado en su celda y puede desbordarla."""
    origen = TTFont(STIX)
    glifos, mapa = origen.getGlyphSet(), origen.getBestCmap()
    em = origen["head"].unitsPerEm
    ancho, alto = CELDA[0] * 100, CELDA[1] * 100
    colores = sorted({tinta(RAMPAS[tema][m], n) for cifra, n, m in codigos})
    formas = {".notdef": TTGlyphPen(None).glyph(), "space": TTGlyphPen(None).glyph()}
    marco = TTGlyphPen(None)  # caja que abarca lo que pueda desbordar el dígito más grande
    marco.moveTo((-500, -600))
    for punto in ((-500, 1200), (ancho + 500, 1200), (ancho + 500, -600)):
        marco.lineTo(punto)
    marco.closePath()
    formas["marco"] = marco.glyph()
    for cifra, nivel in sorted({(c, n) for c, n, m in codigos}):
        glifo = glifos[mapa[ord(cifra)]]
        caja = BoundsPen(glifos)
        glifo.draw(caja)
        cuerpo = (CHICO + (GRANDE - CHICO) * (nivel / (NIVELES - 1)) ** .9) * 100 / em
        x = ancho / 2 - (caja.bounds[0] + caja.bounds[2]) / 2 * cuerpo
        y = (400 - alto / 2) - (caja.bounds[1] + caja.bounds[3]) / 2 * cuerpo
        pluma = TTGlyphPen(None)
        glifo.draw(TransformPen(Cu2QuPen(pluma, 3), (cuerpo, 0, 0, cuerpo, x, y)))
        formas[f"d{cifra}n{nivel}"] = pluma.glyph()
    capas, cmap = {}, {32: "space"}
    for (cifra, nivel, material), indice in codigos.items():
        formas[f"k{indice}"] = formas["marco"]
        cmap[PRIMER_CODIGO + indice] = f"k{indice}"
        capas[f"k{indice}"] = [(f"d{cifra}n{nivel}", colores.index(tinta(RAMPAS[tema][material], nivel)))]

    obra = FontBuilder(1000, isTTF=True)
    obra.setupGlyphOrder(list(formas))
    obra.setupCharacterMap(cmap)
    obra.setupGlyf(formas)
    obra.setupHorizontalMetrics({n: (ancho, getattr(obra.font["glyf"][n], "xMin", 0) or 0) for n in formas})
    obra.setupHorizontalHeader(ascent=800, descent=-200)
    obra.setupNameTable({"familyName": "lirio", "styleName": "Regular"})
    obra.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=1200, usWinDescent=600)
    obra.setupPost(keepGlyphNames=False)
    obra.setupCOLR(capas, version=0)
    obra.setupCPAL([[tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,) for c in colores]])
    obra.font.flavor = "woff2"
    salida = io.BytesIO()
    obra.font.save(salida)
    return base64.b64encode(salida.getvalue()).decode()


def animar(imagenes, segundos, tema, etiqueta):
    """SVG transparente con todos los cuadros en una tira."""
    conversor = Conversor()
    for imagen in imagenes[-6:]:  # calienta la memoria para que el bucle cierre sin salto
        conversor.convertir(*imagen)
    codigos = {}
    filas, columnas = imagenes[0][0].shape[0] // SY, imagenes[0][0].shape[1] // SX
    cuadros = [conversor.convertir(*imagen) for imagen in imagenes]
    tira = "".join(rejilla_a_filas(*cuadro, codigos, i * (filas + RESPIRO), desde)
                   for desde in range(0, filas, FRANJA) for i, cuadro in enumerate(cuadros))
    ancho, alto = columnas * CELDA[0], filas * CELDA[1]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" role="img" aria-label="{etiqueta}">
<style>
@font-face{{font-family:lirio;src:url(data:font/woff2;base64,{fuente_a_color(codigos, tema)})}}
.tira text{{font:10px lirio;white-space:pre}}
.tira{{animation:mecer {segundos}s steps({len(imagenes)}) infinite}}
@keyframes mecer{{to{{transform:translateY(-{len(imagenes) * (filas + RESPIRO) * CELDA[1]}px)}}}}
@media (prefers-reduced-motion:reduce){{.tira{{animation:none}}}}
</style>
<g class="tira">{tira}</g>
</svg>
"""
