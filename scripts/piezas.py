"""Dibuja las piezas fijas del perfil: el muro de senjafuda (tecnologías), el noren (áreas) y el sello final.

Se ejecuta a mano y necesita fonttools, Cascadia Code (OFL) y una fuente japonesa. Los logos de iconos.json
son de Simple Icons (CC0); el de PowerShell está dibujado aquí.

    python scripts/piezas.py [ruta/CascadiaCode.ttf] [ruta/fuente-japonesa]
"""

import json
import pathlib
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTCollection, TTFont
from fontTools.varLib.instancer import instantiateVariableFont

RAIZ = pathlib.Path(__file__).resolve().parent.parent
LATINA = sys.argv[1] if len(sys.argv) > 1 else "C:/Windows/Fonts/CascadiaCode.ttf"
JAPONESA = sys.argv[2] if len(sys.argv) > 2 else "C:/Windows/Fonts/YuGothB.ttc"

NOCHE = "#000000"
ROJO = "#c4121e"
TELA = "#a20e1a"
TELA_PLIEGUE = "#840914"
HUESO = "#f3e6dc"
HUESO_TENUE = "#f2bdb4"
MADERA = "#2a1512"

TECNOLOGIAS = ["python", "django", "typescript", "react", "postgres", "redis", "docker", "tailwind", "vite",
               "linux", "bash", "powershell", "git"]
# 裏 y 表 son el revés y la cara de una misma tela: back y front.
AREAS = [
    ("裏", "backend", "django · drf · celery"),
    ("守", "security", "hardening · 2fa · audits"),
    ("表", "frontend", "react · typescript"),
    ("運", "ops", "docker · postgres · ci"),
]
POWERSHELL = ("M6.2 3.2h16.1c.9 0 1.5.8 1.3 1.7l-3.2 14.2c-.2 1-1.1 1.7-2.1 1.700H1.700c-.9 0-1.5-.8-1.3-1.7"
              "L3.6 4.900c.2-1 1.5-1.7 2.6-1.700zM8 6.300l-1.3 1.5 4.7 4.2-6.3 4.5 1.1 1.6 8-5.800v-1.200zM12.3 16v1.900h5.600V16z")


class Letra:
    """Convierte texto en trazos para que se vea igual en cualquier equipo."""

    def __init__(self, fuente):
        self.glifos, self.mapa = fuente.getGlyphSet(), fuente.getBestCmap()
        self.em = fuente["head"].unitsPerEm

    def ancho(self, texto, tamano):
        return sum(self.glifos[self.mapa[ord(c)]].width for c in texto) * tamano / self.em

    def trazo(self, texto, x, y, tamano, ancla="inicio"):
        if ancla == "medio":
            x -= self.ancho(texto, tamano) / 2
        escala, ruta = tamano / self.em, ""
        for caracter in texto:
            glifo = self.glifos[self.mapa[ord(caracter)]]
            pluma = SVGPathPen(self.glifos, ntos=lambda v: f"{v:.1f}".removesuffix(".0"))
            glifo.draw(TransformPen(pluma, (escala, 0, 0, -escala, x, y)))
            ruta += pluma.getCommands()
            x += glifo.width * escala
        return ruta


def abrir(ruta, peso=None):
    fuente = TTCollection(ruta).fonts[0] if ruta.lower().endswith(".ttc") else TTFont(ruta)
    return Letra(instantiateVariableFont(fuente, {"wght": peso}) if peso else fuente)


def lienzo(ancho, alto, etiqueta, contenido):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" '
            f'role="img" aria-label="{etiqueta}">\n{contenido}\n</svg>\n')


def muro(negrita):
    """Senjafuda: las tiras con nombres que los peregrinos pegan en las puertas de los templos."""
    iconos = json.loads((RAIZ / "scripts" / "iconos.json").read_text(encoding="utf-8")) | {"powershell": POWERSHELL}
    ancho, alto, separacion = 58, 172, 8
    tiras = []
    for indice, nombre in enumerate(TECNOLOGIAS):
        x = indice * (ancho + separacion)
        texto = negrita.trazo(nombre, 0, 0, 18)
        tiras.append(
            f'<g transform="translate({x} 0)">'
            f'<rect x="1" y="1" width="{ancho - 2}" height="{alto - 2}" fill="{NOCHE}" stroke="{ROJO}" stroke-width="2"/>'
            f'<rect x="5" y="5" width="{ancho - 10}" height="{alto - 10}" fill="none" stroke="{ROJO}" stroke-width=".8"/>'
            f'<path fill="{ROJO}" transform="translate({ancho / 2 - 13} 14) scale({26 / 24:.4f})" d="{iconos[nombre]}"/>'
            f'<path fill="{HUESO}" transform="translate({ancho / 2 - 4.6} 52) rotate(90)" d="{texto}"/></g>')
    return lienzo(850, alto, ", ".join(TECNOLOGIAS), "\n".join(tiras))


def noren(negrita, normal, kanji):
    """Noren: la cortina de tela partida que cuelga en la entrada de los locales."""
    ancho, alto, margen = 850, 214, 14
    panel = (ancho - 2 * margen) / len(AREAS)
    arriba, abajo, corte = 24, 200, 52
    piezas = []
    for indice, (signo, nombre, detalle) in enumerate(AREAS):
        x0, x1 = margen + indice * panel, margen + (indice + 1) * panel
        i, d = x0 + (0 if indice == 0 else 2), x1 - (0 if indice == len(AREAS) - 1 else 2)
        cx = (x0 + x1) / 2
        piezas.append(
            f'<clipPath id="t{indice}"><path d="M{x0 - .5:.1f} {arriba}H{x1 + .5:.1f}V{corte}L{d:.1f} {corte + 6}V{abajo}'
            f'q{-(d - i) / 4:.1f} 9 {-(d - i) / 2:.1f} 2t{-(d - i) / 2:.1f} -2V{corte + 6}L{x0 - .5:.1f} {corte}z"/></clipPath>'
            f'<g clip-path="url(#t{indice})"><rect x="{x0 - 1:.1f}" y="{arriba}" width="{x1 - x0 + 2:.1f}" height="200" fill="{TELA}"/>'
            f'<path fill="{TELA_PLIEGUE}" d="M{i + 9:.1f} {arriba}h5l3 200h-13zM{d - 15:.1f} {arriba}h5l6 200h-13z"/></g>')
        for tira in (x0 + 26, cx - 7, x1 - 40):
            piezas.append(f'<rect x="{tira:.1f}" y="6" width="14" height="20" fill="{TELA}"/>')
        piezas.append(
            f'<path fill="{HUESO}" d="{kanji.trazo(signo, cx, 118, 66, "medio")}"/>'
            f'<path fill="{HUESO}" d="{negrita.trazo(nombre, cx, 152, 19, "medio")}"/>'
            f'<path fill="{HUESO_TENUE}" d="{normal.trazo(detalle, cx, 176, 12.2, "medio")}"/>')
    vara = f'<rect x="0" y="9" width="{ancho}" height="8" rx="4" fill="{MADERA}"/>'
    etiqueta = "; ".join(f"{nombre}: {detalle}" for signo, nombre, detalle in AREAS)
    return lienzo(ancho, alto, etiqueta, vara + "\n" + "\n".join(piezas))


def sello(kanji):
    """終, «fin»: el cartel con que terminan las películas japonesas antiguas."""
    return lienzo(48, 48, "eof", f'<rect width="48" height="48" rx="5" fill="{ROJO}"/>'
                  f'<rect x="3.5" y="3.5" width="41" height="41" rx="3" fill="none" stroke="{HUESO}" stroke-width="1.2"/>'
                  f'<path fill="{HUESO}" d="{kanji.trazo("終", 24, 36, 31, "medio")}"/>')


if __name__ == "__main__":
    negrita, normal, kanji = abrir(LATINA, 700), abrir(LATINA, 500), abrir(JAPONESA)
    for archivo, dibujo in (("stack.svg", muro(negrita)), ("areas.svg", noren(negrita, normal, kanji)),
                            ("fin.svg", sello(kanji))):
        destino = RAIZ / "assets" / archivo
        destino.write_text(dibujo, encoding="utf-8", newline="\n")
        print(archivo, f"{destino.stat().st_size / 1024:.0f} KB")
