"""Modelo 3D de lirios araña rojos (Lycoris radiata) y su render a una imagen de tonos y materiales.

Cada cabeza es una umbela de varias flores. Un pétalo es una cinta que sale del centro, se abre, se ondula y se
riza hacia atrás hasta mostrar el reverso; los estambres salen con la flor y suben en arco. `Escena.cuadro(t)`
dibuja el instante t (0 a 1, en bucle) con un búfer de profundidad. Necesita numpy y opencv.
"""

import math
import random

import cv2
import numpy as np

ARRIBA = np.array([0.0, 1.0, 0.0])
LUZ = np.array([-.42, .58, .70])
LUZ = LUZ / np.linalg.norm(LUZ)

VACIO, PETALO, REVERSO, FILAMENTO, ANTERA, TALLO, LETRA = range(7)

# (giro, altura) en grados de las flores de una umbela: la primera mira de frente.
FLORES = ((3, 20), (70, 2), (-68, 0), (128, 34), (-126, 36))


def unitario(v):
    return v / np.linalg.norm(v)


class Petalo:
    def __init__(self, centro, eje, giro, largo, ancho, azar, apagado=0.0):
        self.centro, self.eje, self.largo, self.ancho, self.apagado = centro, eje, largo, ancho, apagado
        lado = unitario(np.cross(eje, ARRIBA))
        alto = np.cross(lado, eje)
        self.radial = math.cos(giro) * lado + math.sin(giro) * alto
        self.tangente = np.cross(eje, self.radial)
        self.salida = math.radians(azar.uniform(46, 58))
        self.apertura = math.radians(azar.uniform(34, 50))
        self.rizo = math.radians(azar.uniform(120, 200))
        self.fases = [azar.uniform(0, 6.28) for vez in range(3)]
        self.onda = azar.uniform(.16, .28)
        self.torsion = azar.uniform(-.35, .35)
        self.vaiven = azar.uniform(.7, 1.3)
        # Puntos suficientes para que la superficie no deje huecos al proyectarla.
        self.s = np.linspace(0, 1, round(largo * 1.5) + 20)[:, None]
        self.v = np.linspace(-1, 1, round(ancho * 3.2) + 8)[None, :]

    def puntos(self, t):
        """Devuelve posición, tono y material de la cinta en el instante t."""
        s, v = self.s, self.v
        vaiven = self.vaiven * math.sin(2 * math.pi * t + self.fases[2])
        angulo = self.salida + self.apertura * s + (self.rizo + .34 * vaiven) * s ** 4.2 + .09 * vaiven * s
        paso = self.largo / (len(s) - 1)
        a_eje = np.cumsum(np.cos(angulo), 0) * paso
        a_radio = np.cumsum(np.sin(angulo), 0) * paso
        ancho = self.ancho * (.20 * (1 - s) ** 1.5 + .98 * np.sin(np.pi * s ** .86) ** .78)
        borde = np.abs(v) ** 1.6
        fase = np.where(v > 0, self.fases[0], self.fases[1])
        ancho_v = ancho * v * (1 + .10 * borde * np.sin(15 * s + fase))
        ondula = ancho * borde * (.30 + self.onda * 2.1 * np.sin(11.5 * s + fase + .6 * vaiven) * np.minimum(1, s * 2.2))
        giro = self.torsion * s ** 1.5 + .12 * vaiven * s
        normal = np.sin(angulo)[..., None] * self.eje - np.cos(angulo)[..., None] * self.radial
        transversal = np.cos(giro)[..., None] * self.tangente + np.sin(giro)[..., None] * normal
        normal = np.cos(giro)[..., None] * normal - np.sin(giro)[..., None] * self.tangente
        p = (self.centro + a_eje[..., None] * self.eje + a_radio[..., None] * self.radial
             + ancho_v[..., None] * transversal + ondula[..., None] * normal)

        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        n *= np.sign(np.sum(n * normal, -1, keepdims=True) + 1e-9)
        frente = n[..., 2] > 0
        luz = np.clip(np.where(frente, 1, -1) * (n @ LUZ), 0, 1)
        # Base en sombra, pliegue central, vetas y filo claro.
        tono = .30 + .62 * luz
        tono *= .42 + .58 * np.clip((s - .10 - .10 * np.abs(v)) / .26, 0, 1)
        tono -= .26 * np.exp(-(v / .10) ** 2) * np.clip(1.15 - s, 0, 1)
        tono -= .07 * np.maximum(0, np.sin(v * 15)) * np.clip(s * 2, 0, 1)
        filo = np.clip((np.abs(v) - .80) / .12, 0, 1) * np.clip(s * 3.2, .25, 1)
        tono = tono + (1.0 - tono) * filo * .85
        tono = np.where(frente, tono, .16 + .30 * luz + .18 * filo)
        tono = tono * (1 - self.apagado)
        material = np.where(frente, PETALO, REVERSO)
        return p.reshape(-1, 3), np.clip(tono, .05, 1).ravel(), material.ravel()


class Estambre:
    def __init__(self, centro, eje, radio, azar, apagado=0.0):
        self.centro, self.apagado = centro, apagado
        self.largo, self.grano = radio * azar.uniform(1.8, 2.35), max(3.2, radio * .040)
        horizontal = eje - ARRIBA * eje.dot(ARRIBA)
        self.horizontal = unitario(horizontal)
        self.costado = np.cross(ARRIBA, self.horizontal)
        self.inicial = math.asin(np.clip(eje.dot(ARRIBA), -1, 1)) + math.radians(azar.uniform(-18, 14))
        self.final = math.radians(azar.uniform(74, 108))
        self.lateral = math.radians(azar.uniform(-34, 34))
        self.vaiven, self.fase = azar.uniform(.7, 1.3), azar.uniform(0, 6.28)

    def puntos(self, t):
        s = np.linspace(0, 1, round(self.largo * 2))
        vaiven = self.vaiven * math.sin(2 * math.pi * t + self.fase)
        elevacion = self.inicial + (self.final - self.inicial) * s ** 1.15 + .13 * vaiven * s
        lateral = self.lateral * (1 - .5 * s) + .08 * vaiven * s
        d = (np.cos(elevacion) * np.cos(lateral))[:, None] * self.horizontal
        d = d + (np.cos(elevacion) * np.sin(lateral))[:, None] * self.costado + np.sin(elevacion)[:, None] * ARRIBA
        p = self.centro + np.cumsum(d, 0) * self.largo / len(s)
        tono = (.62 + .38 * s) * (1 - self.apagado)
        # Antera: un grano ovalado, cruzado respecto del filamento.
        a, r = np.linspace(0, 2 * math.pi, 26)[:, None], np.linspace(.2, 1, 5)[None, :]
        cruz = unitario(np.array([-d[-1][1], d[-1][0], 0]) + .5 * d[-1] * np.array([1, 1, 0]))
        otro = np.array([-cruz[1], cruz[0], 0])
        grano = (p[-1] + (np.cos(a) * r * self.grano)[..., None] * cruz
                 + (np.sin(a) * r * self.grano * .55)[..., None] * otro).reshape(-1, 3)
        return (np.concatenate([p, grano]), np.append(tono, np.full(len(grano), 1 - self.apagado)),
                np.append(np.full(len(p), FILAMENTO), np.full(len(grano), ANTERA)))


class Planta:
    """Una umbela con su tallo; `x`, `y` es la posición de la cabeza en el lienzo y `pie` la del suelo."""

    def __init__(self, semilla, x, y, radio, pie, profundidad=0.0, estambres=6, brisa=1.0, densidad=1.0, comba=.22):
        azar = random.Random(semilla)
        self.x, self.y, self.pie, self.z, self.radio = x, y, pie, profundidad, radio
        self.fase, self.brisa, self.densidad, self.comba = azar.uniform(0, 6.28), brisa, densidad, comba
        self.partes = []
        ladeo = azar.uniform(-12, 12)
        for giro, altura in FLORES:
            giro = math.radians(giro + ladeo + azar.uniform(-6, 6))
            altura = math.radians(altura + azar.uniform(-6, 6))
            eje = np.array([math.sin(giro) * math.cos(altura), math.sin(altura), math.cos(giro) * math.cos(altura)])
            centro = eje * radio * .42 + ARRIBA * radio * .10
            arranque = azar.uniform(0, math.pi / 3)
            apagado = float(np.clip(.34 - .40 * eje[2], 0, .62))
            for i in range(6):
                self.partes.append(Petalo(centro, eje, arranque + i * math.pi / 3 + azar.uniform(-.13, .13),
                                          radio * azar.uniform(1.18, 1.42), radio * azar.uniform(.125, .150), azar, apagado))
            for i in range(estambres if eje[2] > 0 else estambres - 2):
                self.partes.append(Estambre(centro + eje * radio * .05, eje, radio, azar, apagado * .8))

    def puntos(self, t):
        grupos = [parte.puntos(t) for parte in self.partes]
        p, tono, material = (np.concatenate([g[i] for g in grupos]) for i in range(3))
        vaiven = self.brisa * (.030 * math.sin(2 * math.pi * t + self.fase) + .010 * math.sin(4 * math.pi * t + self.fase))
        alto = self.pie[1] - self.y
        dx = self.x + math.sin(vaiven) * alto - 0
        dy = self.y + (1 - math.cos(vaiven)) * alto
        c, s = math.cos(-vaiven * 1.6), math.sin(-vaiven * 1.6)
        x = dx + p[:, 0] * c - p[:, 1] * s
        y = dy - (p[:, 0] * s + p[:, 1] * c)
        z = p[:, 2] + self.z

        # Tallo: cilindro que se curva con la brisa.
        u = np.linspace(0, 1, 520)[:, None]
        w = np.linspace(-1, 1, 15)[None, :]
        grosor = self.radio * (.050 + .012 * (1 - u))
        medio = ((dx + self.pie[0]) / 2 + (self.pie[0] - self.x) * self.comba, (dy + self.pie[1]) / 2)
        tx = u ** 2 * dx + 2 * u * (1 - u) * medio[0] + (1 - u) ** 2 * self.pie[0] + w * grosor
        ty = u ** 2 * dy + 2 * u * (1 - u) * medio[1] + (1 - u) ** 2 * self.pie[1] + 0 * w
        ttono = np.broadcast_to((.30 + .48 * np.sqrt(np.clip(1 - (w + .35) ** 2, 0, 1))) * (.45 + .55 * u), tx.shape)
        return (np.concatenate([x, tx.ravel()]), np.concatenate([y, ty.ravel()]),
                np.concatenate([z, np.full(tx.size, self.z - self.radio * .05)]),
                np.concatenate([tono, ttono.ravel()]), np.concatenate([material, np.full(tx.size, TALLO)]))


class Escena:
    def __init__(self, plantas, ancho, alto, escala):
        """`escala` = subpíxeles por unidad del lienzo, en x e y."""
        self.plantas, self.escala = plantas, escala
        self.sombra = (max(3, round(7 * escala[0])), max(3, round(7 * escala[1])))
        self.columnas, self.filas = round(ancho * escala[0]), round(alto * escala[1])

    def cuadro(self, t):
        grupos = [planta.puntos(t) for planta in self.plantas]
        x, y, z, tono, material = (np.concatenate([g[i] for g in grupos]) for i in range(5))
        cual = np.repeat(np.arange(len(grupos)), [len(g[0]) for g in grupos])
        px, py = (x * self.escala[0]).astype(int), (y * self.escala[1]).astype(int)
        dentro = (px >= 0) & (px < self.columnas) & (py >= 0) & (py < self.filas)
        indice = (py * self.columnas + px)[dentro]
        z, tono, material, cual = z[dentro], tono[dentro], material[dentro], cual[dentro]
        z = np.where(material == ANTERA, z + 1e4, z)  # la antera siempre se ve
        orden = np.argsort(z, kind="stable")
        def volcar(valores, vacio, tipo):
            lienzo = np.full(self.filas * self.columnas, vacio, tipo)
            lienzo[indice[orden]] = valores[orden]
            return lienzo.reshape(self.filas, self.columnas)

        imagen, materiales, plantas = volcar(tono, 0, np.float32), volcar(material, 0, np.uint8), volcar(cual, 0, np.uint8)
        # Sombra de contacto: lo que queda justo detrás de un pétalo se oscurece y así cada uno se recorta.
        solido = np.isin(materiales, (PETALO, REVERSO, TALLO, LETRA))
        fondo = np.where(solido, volcar(z, -1e6, np.float32), -1e6).astype(np.float32)
        fondo = cv2.morphologyEx(fondo, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        nucleo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, self.sombra)
        salto = cv2.dilate(fondo, nucleo) - fondo
        imagen = np.where(solido & (salto > 9), imagen * np.clip(1.15 - salto / 22, .16, 1), imagen)
        # Contorno: lo que un cuerpo tapa justo a su lado, más el borde de cada cuerpo contra el vacío.
        orilla = cv2.erode(solido.astype(np.uint8), np.ones((3, 3), np.uint8)) == 0
        contorno = solido & (orilla | (cv2.dilate(fondo, np.ones((3, 3), np.uint8)) - fondo > 5))
        return imagen, materiales, np.array([p.densidad for p in self.plantas], np.float32)[plantas], contorno
