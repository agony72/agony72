"""Ensambla boot/agony.asm sin herramientas externas: una tabla con las instrucciones que usa ese programa.

El dibujo del lirio llena todo lo que el código deja libre, así que la imagen sale siempre de 512 bytes justos.
"""

import pathlib
import re

FUENTE = pathlib.Path(__file__).resolve().parent.parent / "boot" / "agony.asm"
BASE, SECTOR = 0x7C00, 512

# {b} es un byte inmediato, {w} una palabra, {r} un salto corto y {R} una llamada cercana.
TABLA = [
    (r"xor (ax|bx|dx), \1", {"ax": "31C0", "bx": "31DB", "dx": "31D2"}),
    (r"mov (ds|ss), ax", {"ds": "8ED8", "ss": "8ED0"}),
    (r"mov (al|ah), (\w+)", {"al": "B0{b}", "ah": "B4{b}"}),
    (r"mov (ax|cx|dx|bx|sp|si|di), (\w+)", {"ax": "B8{w}", "cx": "B9{w}", "dx": "BA{w}", "bx": "BB{w}",
                                            "sp": "BC{w}", "si": "BE{w}", "di": "BF{w}"}),
    (r"add (di), (\w+)", {"di": "83C7{b}"}),
    (r"add (dx), (\w+)", {"dx": "81C2{w}"}),
    (r"sub (di|ax), (\w+)", {"di": "83EF{b}", "ax": "83E8{b}"}),
    (r"(and|cmp|sbb) al, (\w+)", {"and": "24{b}", "cmp": "3C{b}", "sbb": "1C{b}"}),
    (r"(shr) al, (\w+)", {"shr": "C0E8{b}"}),
    (r"(push) (\d\w+)", {"push": "68{w}"}),
    (r"(int) (\w+)", {"int": "CD{b}"}),
    (r"(mov) word \[es:di\], (\w+)", {"mov": "26C705{w}"}),
    (r"(loop|jnz|jnc|jmp) (\w+)", {"loop": "E2{r}", "jnz": "75{r}", "jnc": "73{r}", "jmp": "EB{r}"}),
    (r"(call) (\w+)", {"call": "E8{R}"}),
]
FIJAS = {
    "pop es": "07", "push ax": "50", "pop ax": "58", "dec dx": "4A", "div bx": "F7F3", "test ax, ax": "85C0",
    "mov [es:di], dx": "268915", "mov ah, al": "88C4", "xchg al, ah": "86C4", "cld": "FC", "lodsb": "AC",
    "stosw": "AB", "xlatb": "D7", "das": "2F", "hlt": "F4", "ret": "C3",
}


def numero(texto, etiquetas):
    if texto in etiquetas:
        return etiquetas[texto]
    return int(texto[:-1], 16) if texto.endswith("h") else int(texto)


def codificar(linea, lugar, etiquetas):
    if linea in FIJAS:
        return bytes.fromhex(FIJAS[linea])
    if linea.startswith("db "):
        return bytes(numero(n.strip(), etiquetas) for n in linea[3:].split(","))
    for patron, formas in TABLA:
        calce = re.fullmatch(patron, linea)
        if not calce or calce[1] not in formas:
            continue
        forma = formas[calce[1]]
        clase = forma[-2] if forma.endswith("}") else ""
        cabeza = bytes.fromhex(forma.split("{")[0])
        if not clase:
            return cabeza
        valor, largo = numero(calce[calce.lastindex], etiquetas), 2 if clase in "wR" else 1
        if clase in "rR":
            valor -= lugar + len(cabeza) + largo
            assert clase == "R" or -128 <= valor < 128, linea
        return cabeza + (valor % 256 ** largo).to_bytes(largo, "little")
    raise ValueError(f"instrucción sin traducir: {linea}")


def codigo():
    """Bytes del programa, colocado para terminar justo antes de la firma."""
    lineas = [linea.split(";")[0].strip() for linea in FUENTE.read_text(encoding="utf-8").splitlines()]
    lineas = [linea for linea in lineas[lineas.index("codigo:"):] if linea and not linea.startswith("dw ")]
    etiquetas, inicio = {linea[:-1]: BASE for linea in lineas if linea.endswith(":")}, BASE
    for vuelta in range(3):  # las etiquetas se asientan en la segunda vuelta
        salida = b""
        for linea in lineas:
            if linea.endswith(":"):
                etiquetas[linea[:-1]] = inicio + len(salida)
            else:
                salida += codificar(linea, inicio + len(salida), etiquetas) if vuelta else codificar_a_ciegas(linea)
        inicio = BASE + SECTOR - 2 - len(salida)
    return salida


def codificar_a_ciegas(linea):
    """Primera vuelta: solo importa el largo, así que toda etiqueta vale lo mismo que el lugar actual."""
    return codificar(linea, BASE, {nombre: BASE for nombre in re.findall(r"[a-z]{3,}", linea)})


def armar(dibujo):
    """El sector completo: salto, dibujo, programa y firma."""
    programa = codigo()
    libre = SECTOR - 2 - 3 - len(programa)
    assert len(dibujo) == libre, f"el dibujo debe medir {libre} bytes"
    return b"\xE9" + libre.to_bytes(2, "little") + dibujo + programa + b"\x55\xAA"
