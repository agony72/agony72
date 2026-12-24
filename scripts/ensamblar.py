"""Ensamblador mínimo de 16 bits para boot/agony.asm: conoce solo las instrucciones que usa ese programa.

Entiende la sintaxis de NASM y elige las mismas codificaciones, así que el .asm también se puede ensamblar con él.
"""

import pathlib
import re
import struct

FUENTE = pathlib.Path(__file__).resolve().parent.parent / "boot" / "agony.asm"
BASE, SECTOR = 0x7C00, 512

R8, R16 = ("al", "cl", "dl", "bl", "ah", "ch", "dh", "bh"), ("ax", "cx", "dx", "bx", "sp", "bp", "si", "di")
SEGMENTOS = {"es": 0, "ss": 2, "ds": 3, "fs": 4, "gs": 5}
ARITMETICA = {"add": 0, "or": 1, "adc": 2, "sbb": 3, "and": 4, "sub": 5, "xor": 6, "cmp": 7}
SALTOS = {"jb": 2, "jnz": 5, "jne": 5, "jz": 4, "je": 4, "jbe": 6, "ja": 7, "jns": 9, "jge": 13, "jle": 14}
FIJAS = {
    "fninit": "DBE3", "fsincos": "D9FB", "fld1": "D9E8", "fldl2e": "D9EA", "fabs": "D9E1", "stosb": "AA", "ret": "C3",
    "out dx, al": "EE", "in al, dx": "EC", "pop fs": "0FA1", "pop gs": "0FA9", "pop es": "07", "imul al": "F6E8", "mul al": "F6E0",
}
# Operaciones de la FPU: con memoria (código, campo) y entre registros (primer byte, base del segundo).
FPU_MEMORIA = {
    "fild word": (0xDF, 0), "fist word": (0xDF, 2), "fistp word": (0xDF, 3), "fiadd word": (0xDE, 0), "fimul word": (0xDE, 1),
    "fidiv word": (0xDE, 6), "fidivr word": (0xDE, 7), "fmul dword": (0xD8, 1), "fsub dword": (0xD8, 4), "fst dword": (0xD9, 2),
}
FPU_CIMA = {"fmul": 0xC8, "fsub": 0xE0}                                            # op st0, stN
FPU_SACA = {"faddp": 0xC0, "fmulp": 0xC8, "fsubrp": 0xE0, "fsubp": 0xE8}           # op stN, st0 y suelta la cima


class Ensamblador:
    def __init__(self, texto):
        self.valores, self.lineas = {}, []
        for linea in texto.splitlines():
            linea = linea.split(";")[0].strip()
            if linea.startswith("%define"):
                nombre, valor = linea.split()[1:]
                self.valores[nombre] = int(valor)
            elif linea and not linea.startswith(("bits", "org")):
                self.lineas.append(linea)

    def numero(self, texto):
        total = 0
        for signo, parte in re.findall(r"([+-]?)\s*(\w+)", texto):
            if parte in self.valores:
                valor = self.valores[parte]
            elif re.fullmatch(r"\d[\dA-F]*h", parte):
                valor = int(parte[:-1], 16)
            elif parte.isdigit():
                valor = int(parte)
            else:
                self.faltan.add(parte)
                valor = self.valores.get("datos", BASE)
            total += -valor if signo == "-" else valor
        return total

    def memoria(self, texto, campo):
        """Devuelve (prefijo, modrm y desplazamiento) de un operando como [bp+si+radio] o [gs:di+CENTRO]."""
        dentro = texto.strip("[]")
        prefijo = b""
        if ":" in dentro:
            segmento, dentro = dentro.split(":")
            prefijo = {"fs": b"\x64", "gs": b"\x65"}[segmento]
        if dentro == "di":
            return prefijo, bytes([campo << 3 | 5])
        if dentro.startswith("di+"):
            return prefijo, bytes([0x80 | campo << 3 | 5]) + struct.pack("<H", self.numero(dentro[3:]))
        rm, resto = (2, dentro[6:]) if dentro.startswith("bp+si+") else (6, dentro[3:])
        lejos = self.numero(resto) - self.valores.get("datos", BASE)
        assert -128 <= lejos < 128 or self.faltan or self.vuelta < 3, texto
        return prefijo, bytes([0x40 | campo << 3 | rm, lejos & 255])

    def codificar(self, linea, aqui):
        if linea in FIJAS:
            return bytes.fromhex(FIJAS[linea])
        orden, resto = (linea.split(None, 1) + [""])[:2]
        partes = [p.strip() for p in resto.split(",")] if resto else []
        if orden in ("dw", "dd"):
            return struct.pack("<f", float(resto)) if orden == "dd" else struct.pack("<H", self.numero(resto) & 0xFFFF)
        if orden == "db":
            return resto.strip('"').encode("ascii")
        if orden == "times":
            return bytes(max(0, BASE + SECTOR - 2 - aqui))
        if orden in SALTOS or orden in ("jmp", "call", "loop"):
            destino = self.numero(partes[0].split()[-1])
            if "near" in resto or orden == "call":
                cabeza = {"jmp": b"\xE9", "call": b"\xE8"}.get(orden) or bytes([0x0F, 0x80 | SALTOS[orden]])
                return cabeza + struct.pack("<H", destino - aqui - len(cabeza) - 2 & 0xFFFF)
            salto = destino - aqui - 2
            assert -128 <= salto < 128 or self.vuelta < 3, f"salto largo: {linea} ({salto})"
            return bytes([{"loop": 0xE2, "jmp": 0xEB}.get(orden) or 0x70 | SALTOS[orden], salto & 255])
        if orden[0] == "f":
            return self.flotante(orden, partes)
        a, b = (partes + ["", ""])[:2]
        if orden in ("inc", "dec"):
            alta = 0x48 if orden == "dec" else 0x40
            if a in R16:
                return bytes([alta | R16.index(a)])
            if a in R8:
                return bytes([0xFE, 0x80 | alta | R8.index(a)])
            return b"\xFF" + self.memoria(a.split()[1], int(orden == "dec"))[1]
        if orden == "int":
            return bytes([0xCD, self.numero(a)])
        if orden == "push":
            return b"\x68" + struct.pack("<H", self.numero(a))
        if orden in ("shl", "shr"):
            ancha, campo, cuanto = a in R16, 4 if orden == "shl" else 5, self.numero(b)
            modo = 0xC0 | campo << 3 | (R16 if ancha else R8).index(a)
            return bytes([0xD0 | ancha, modo]) if cuanto == 1 else bytes([0xC0 | ancha, modo, cuanto])
        if orden == "imul":
            return b"\x69" + self.memoria(b, R16.index(a))[1] + struct.pack("<h", self.numero(partes[2]))
        if orden == "xchg":
            prefijo, modo = self.memoria(b, R8.index(a))
            return prefijo + b"\x86" + modo
        if orden == "test":
            if a in R16:
                return bytes([0x85, 0xC0 | R16.index(b) << 3 | R16.index(a)])
            return bytes([0xF6, 0xC0 | R8.index(a), self.numero(b)])
        if orden == "mov":
            return self.mover(a, b)
        return self.aritmetica(ARITMETICA[orden], a, b)

    def mover(self, a, b):
        if a in SEGMENTOS:
            return bytes([0x8E, 0xC0 | SEGMENTOS[a] << 3 | R16.index(b)])
        for lista, ancha in ((R8, 0), (R16, 1)):
            if a in lista and b in lista:
                return bytes([0x88 | ancha, 0xC0 | lista.index(b) << 3 | lista.index(a)])
            if a in lista and b[0] == "[":
                prefijo, modo = self.memoria(b, lista.index(a))
                return prefijo + bytes([0x8A | ancha]) + modo
            if b in lista:
                prefijo, modo = self.memoria(a, lista.index(b))
                return prefijo + bytes([0x88 | ancha]) + modo
            if a in lista:
                valor = self.numero(b)
                return bytes([0xB8 | lista.index(a)]) + struct.pack("<H", valor & 0xFFFF) if ancha else bytes([0xB0 | lista.index(a), valor])
        return b"\xC7" + self.memoria(a.split()[1], 0)[1] + struct.pack("<H", self.numero(b) & 0xFFFF)

    def aritmetica(self, campo, a, b):
        if a.startswith("word"):
            return b"\x83" + self.memoria(a.split()[1], campo)[1] + bytes([self.numero(b) & 255])
        lista, ancha = (R16, 1) if a in R16 else (R8, 0)
        if b in lista:
            return bytes([campo << 3 | ancha, 0xC0 | lista.index(b) << 3 | lista.index(a)])
        if b[0] == "[":
            prefijo, modo = self.memoria(b, lista.index(a))
            return prefijo + bytes([campo << 3 | 2 | ancha]) + modo
        valor = self.numero(b)
        if not ancha:
            return bytes([campo << 3 | 4, valor & 255]) if a == "al" else bytes([0x80, 0xC0 | campo << 3 | lista.index(a), valor & 255])
        if -128 <= valor < 128:
            return bytes([0x83, 0xC0 | campo << 3 | lista.index(a), valor & 255])
        return bytes([0x81, 0xC0 | campo << 3 | lista.index(a)]) + struct.pack("<H", valor & 0xFFFF)

    def flotante(self, orden, partes):
        if partes[0].startswith(("word", "dword")):
            tamano, lugar = partes[0].split()
            codigo, campo = FPU_MEMORIA[f"{orden} {tamano}"]
            return bytes([codigo]) + self.memoria(lugar, campo)[1]
        primero = int(partes[0][2:])
        if orden == "fld":
            return bytes([0xD9, 0xC0 | primero])
        if orden == "fxch":
            return bytes([0xD9, 0xC8 | primero])
        if orden in FPU_SACA:
            return bytes([0xDE, FPU_SACA[orden] | primero])
        if primero:  # fmul stN, st0
            return bytes([0xDC, 0xC8 | primero])
        return bytes([0xD8, FPU_CIMA[orden] | int(partes[1][2:])])

    def armar(self):
        for self.vuelta in range(1, 5):  # las etiquetas se asientan en las primeras vueltas
            self.faltan, salida, aqui, self.partes = set(), b"", BASE, []
            for linea in self.lineas:
                etiqueta = re.match(r"(\w+):\s*", linea)
                if etiqueta:
                    self.valores[etiqueta[1]], linea = aqui, linea[etiqueta.end():]
                if linea.startswith("absolute"):
                    aqui = self.numero(linea.split()[1])
                elif linea.startswith("res"):
                    aqui += {"resw": 2, "resd": 4}[linea.split()[0]] * int(linea.split()[1])
                elif linea:
                    octetos = self.codificar(linea, aqui)
                    self.partes.append((aqui, octetos, linea))
                    salida += octetos
                    aqui += len(octetos)
        assert not self.faltan, f"sin definir: {self.faltan}"
        return salida


def sector():
    ensamblador = Ensamblador(FUENTE.read_text(encoding="utf-8"))
    return ensamblador.armar(), ensamblador


if __name__ == "__main__":
    imagen, obra = sector()
    usados = next(aqui for aqui, octetos, linea in obra.partes if linea.startswith("times")) - BASE
    print(len(imagen), "bytes; ocupados sin la firma:", usados)
