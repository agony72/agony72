"""Arma el sector de arranque (boot/agony.img) y dibuja su volcado hexadecimal para el perfil.

Los 367 bytes que el programa deja libres son un lirio araña: cada cifra hexadecimal es un punto y su valor, la luz.
Se ejecuta a mano y necesita numpy, opencv y fonttools:

    python scripts/sector.py
"""

import numpy as np
import cv2

import ensamblar
from piezas import ANCHO, RAIZ, Letra, lienzo

BOOT = RAIZ / "boot"
FILA, FILAS = 16, ensamblar.SECTOR // 16
# Medidas del volcado en el SVG: paso de cada cifra, hueco entre octetos, alto de línea y esquina.
PASO, HUECO, LINEA, X, Y = 9.2, 5.2, 14.2, 58, 74  # Y deja aire arriba: GitHub recorta los <br>
CUERPO = 15

COLORES = {
    "oscuro": {"texto": "#e6edf3", "tenue": "#8b949e", "vacio": "#262c34", "cuenta": "#f4575a",
               "codigo": ("#484f58", "#7d8590", "#aeb6bf"),
               "petalo": ("#6b1a24", "#d92833", "#fb6d69", "#ffe3de"), "estambre": ("#8a4a50", "#e79a98", "#f3d08a"),
               "tallo": ("#4a5a48", "#8a9c80")},
    "claro": {"texto": "#1f2328", "tenue": "#59636e", "vacio": "#dfe3e8", "cuenta": "#1f2328",
              "codigo": ("#b7bfc8", "#8b949e", "#59636e"),
              "petalo": ("#b7bfc8", "#6e7781", "#32383f", "#0b0d10"), "estambre": ("#e5989b", "#cf222e", "#a40e26"),
              "tallo": ("#8b949e", "#59636e")},
}

# El lirio en un lienzo de 368 x 322: centro, pétalos (curva y luz), estambres y tallo; se refleja a la derecha.
CENTRO = (184, 170)
PETALOS = [([(150, 92), (66, 62), (48, 152)], .86), ([(140, 168), (84, 138), (62, 222), (106, 236)], .84)]
CENTRALES = [([(180, 118), (160, 50), (126, 52)], .94), ([(190, 118), (214, 46), (246, 58)], 1.0)]
ESTAMBRES = [[(110, 150), (20, 188), (14, 78)], [(128, 112), (44, 104), (42, 22)], [(166, 84), (92, 66), (98, 8)]]
CENTRAL = [(186, 100), (180, 60), (184, 6)]
TALLO = [CENTRO, (194, 240), (172, 336)]


def curva(puntos, pasos=200):
    """Curva de Bézier de cualquier grado, por De Casteljau."""
    s = np.linspace(0, 1, pasos)[:, None]
    tramo = [np.array(p, float)[None] for p in puntos]
    while len(tramo) > 1:
        tramo = [a * (1 - s) + b * s for a, b in zip(tramo, tramo[1:])]
    return tramo[0], s[:, 0]


def espejo(puntos):
    return [(368 - x, y) for x, y in puntos]


def lirio():
    """Devuelve (valor de 0 a 15, parte de la flor) para cada cifra de las primeras 23 líneas y media."""
    fino, ancho, alto = 4, FILA * 2, 24
    luz = np.zeros((alto * 14 * fino, 368 * fino), np.float32)
    hilo = np.zeros_like(luz)

    def disco(lamina, p, radio, valor):
        cv2.circle(lamina, (int(p[0] * fino), int(p[1] * fino)), round(radio * fino), float(valor), -1)

    for p in curva(TALLO)[0]:
        disco(luz, p, 6, .52)
    for trazo in [*ESTAMBRES, *map(espejo, ESTAMBRES), CENTRAL]:
        puntos = curva([CENTRO, *trazo])[0]
        for p in puntos:
            disco(luz, p, 2.7, .56)
            disco(hilo, p, 2.7, 1)
        disco(luz, puntos[-1], 6.5, .95)
        disco(hilo, puntos[-1], 6.5, 1)
    for trazo, brillo in [*PETALOS, *((espejo(t), min(1, b + .1)) for t, b in PETALOS), *CENTRALES]:
        puntos, avance = curva([CENTRO, *trazo])
        radios = 9.4 * (.34 + .66 * np.sin(np.pi * np.minimum(1, avance * .9 + .05)) ** .8)
        for p, k, radio in zip(puntos, avance, radios):  # primero un borde oscuro, que separa un pétalo de otro
            if k > .14:
                disco(luz, p, radio + 4, 0)
                disco(hilo, p, radio + 4, 0)
        for p, k, radio in zip(puntos, avance, radios):
            disco(luz, p, radio, brillo * (.30 + .74 * k ** .9))
    chica = cv2.resize(luz, (ancho, alto), interpolation=cv2.INTER_AREA)
    fibra = cv2.resize(hilo * luz, (ancho, alto), interpolation=cv2.INTER_AREA)
    valor = np.clip(np.rint(np.clip(chica * 1.14, 0, 1) ** .9 * 15), 0, 15).astype(int)
    parte = np.where(fibra > chica * .5, "estambre", "petalo").astype(object)
    parte[13:, 12:20] = "tallo"
    return valor, parte


def sector():
    valor, parte = lirio()
    libre = ensamblar.SECTOR - 5 - len(ensamblar.codigo())
    cifras = valor.ravel()[6:6 + libre * 2]  # las 6 primeras cifras son el salto
    dibujo = bytes(int(a) << 4 | int(b) for a, b in zip(cifras[::2], cifras[1::2]))
    return dibujo, ensamblar.armar(dibujo), parte


def mezcla(rampa, parte):
    lugar = min(max(parte, 0), 1) * (len(rampa) - 1)
    a, b = rampa[int(lugar)], rampa[min(int(lugar) + 1, len(rampa) - 1)]
    resto = lugar - int(lugar)
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - resto) + int(b[i:i + 2], 16) * resto):02x}" for i in (1, 3, 5))


def volcado(imagen, parte, largo, fuerte, normal, color):
    """Las 32 líneas en hexadecimal. Agrupa por color para que cada tono sea un solo trazo."""
    trazos = {}
    for lugar, cifra in enumerate(imagen.hex()):
        fila, columna = divmod(lugar, FILA * 2)
        octeto, valor = lugar // 2, int(cifra, 16)
        if octeto < 3 or octeto >= ensamblar.SECTOR - 2:
            tono, letra = color["texto"], fuerte
        elif octeto >= 3 + largo:
            tono, letra = mezcla(color["codigo"], valor / 15), normal
        elif not valor:
            tono, letra = color["vacio"], normal
        else:
            tono = mezcla(color[parte[fila, columna]], (valor - 1) / 14)
            letra = fuerte if valor > 6 else normal
        x = X + columna * PASO + columna // 2 * HUECO
        trazos[tono] = trazos.get(tono, "") + f'<use href="#{"f" if letra is fuerte else "n"}{cifra}" x="{x:.1f}" y="{Y + fila * LINEA:.1f}"/>'
    lugares = "".join(normal.trazo(f"{ensamblar.BASE + i * FILA:04x}", 8, Y + i * LINEA, 12.5) for i in range(FILAS))
    moldes = "".join(f'<path id="{clave}{cifra}" d="{letra.trazo(cifra, 0, 0, CUERPO)}"/>'
                     for clave, letra in (("f", fuerte), ("n", normal)) for cifra in "0123456789abcdef")
    return (f'<defs>{moldes}</defs>\n<path fill="{color["tenue"]}" opacity=".55" d="{lugares}"/>\n'
            + "\n".join(f'<g fill="{tono}">{usos}</g>' for tono, usos in trazos.items()))


def cuenta(letra, x, y, color):
    """La salida real del programa: 1000, 993, 986... al mismo ritmo, y se queda un momento en 6."""
    numeros, alto, cuerpo = list(range(1000, 0, -7)), 60, 52
    ancho = letra.glifos[letra.mapa[ord("0")]].width * cuerpo / letra.em
    cifras = "".join(f'<path id="c{n}" d="{letra.trazo(str(n), 0, 0, cuerpo)}"/>' for n in range(10))
    tira = "".join(f'<use href="#c{c}" x="{(4 - len(str(n)) + i) * ancho:.1f}" y="{44 + fila * alto}"/>'
                   for fila, n in enumerate(numeros) for i, c in enumerate(str(n)))
    ultimo, cuadro = len(numeros) - 1, .12
    total = ultimo * cuadro + 5
    return f"""<defs>{cifras}</defs>
<style>.cuenta{{animation:bajar {total:.2f}s infinite}}
@keyframes bajar{{0%{{transform:none;animation-timing-function:steps({ultimo})}}{ultimo * cuadro / total * 100:.2f}%,100%{{transform:translateY(-{ultimo * alto}px)}}}}
@media (prefers-reduced-motion:reduce){{.cuenta{{animation:none}}}}</style>
<svg x="{x}" y="{y}" width="{4 * ancho + 4:.0f}" height="{alto}"><g class="cuenta" fill="{color}">{tira}</g></svg>"""


def ficha(fuerte, normal, largo, codigo, color):
    x = 500
    titulo = fuerte.trazo("agony.img", x, Y + 102, 17)
    lineas = [("512 bytes. it boots.", 142), (f"{largo} flower", 184), (f"{codigo} code", 204),
              ("  5 jump and signature", 224), ("$ qemu-system-i386 agony.img", 266)]
    texto = "".join(normal.trazo(linea, x, Y - 16 + y, 13.5) for linea, y in lineas)
    return (f'<path fill="{color["texto"]}" d="{titulo}"/>\n<path fill="{color["tenue"]}" d="{texto}"/>\n'
            + cuenta(normal, x - 2, Y + 274, color["cuenta"]))


def main():
    dibujo, imagen, parte = sector()
    BOOT.mkdir(exist_ok=True)
    (BOOT / "lirio.bin").write_bytes(dibujo)
    (BOOT / "agony.img").write_bytes(imagen)
    fuerte, normal = Letra(700), Letra(400)
    codigo = ensamblar.SECTOR - 5 - len(dibujo)
    for tema, color in COLORES.items():
        cuerpo = (volcado(imagen, parte, len(dibujo), fuerte, normal, color) + "\n"
                  + ficha(fuerte, normal, len(dibujo), codigo, color))
        destino = RAIZ / "assets" / f"sector-{tema}.svg"
        etiqueta = "hex dump of a 512-byte boot sector whose bytes draw a red spider lily"
        destino.write_text(lienzo(round(Y + FILAS * LINEA + 8), etiqueta, cuerpo), encoding="utf-8", newline="\n")
        print(destino.name, f"{destino.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
