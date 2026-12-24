; Un lirio araña (Lycoris radiata) en 3D que gira, completo en un sector de arranque de 512 bytes.
;
;   qemu-system-i386 -drive format=raw,file=agony.img
;
; Son 5 flores de 6 pétalos y 6 estambres, sobre un tallo. No hay ningún dibujo guardado: cada pieza es un arco,
;     x = R(1 - cos t)    y = R sen t    z = y v / 37
; que se gira tres veces (dentro de su flor, hacia afuera y alrededor del tallo), se pasa por perspectiva y se
; pinta con búfer de profundidad. El pétalo se cierra solo en punta porque su ancho sigue al seno.
; Un único contador k recorre las 60 piezas: como 5 y 12 son coprimos, k*72 grados elige la flor y k*30 el pétalo.

bits 16
org 7C00h

%define LADO   160              ; pasos a lo largo de cada pieza
%define MEDIO  8                ; pasos a cada lado del nervio
%define PUNTA  156              ; desde aquí el estambre es antera
%define CENTRO 39840            ; 320 * 124 + 160

    xor ax, ax
    mov ss, ax
    mov sp, 7C00h
    mov bp, datos
    fninit
    push 1000h                  ; fs: color
    pop fs
    push 2000h                  ; gs: profundidad
    pop gs
    push 0A000h                 ; es: pantalla
    pop es
    mov al, 13h                 ; 320 x 200, 256 colores
    int 10h

    mov dx, 3C8h                ; paleta: 0-63 pétalo, 64-127 tallo, 128-191 estambre, 192-255 antera
    xor ax, ax
    out dx, al
    inc dx
    xor cx, cx
tinte:
    mov al, cl
    and al, 63
    test cl, 64
    jnz verde
    shl al, 1                   ; pétalo: el rojo sube rápido, lo demás al cuadrado
    cmp al, 63
    jbe rojo
    mov al, 63
rojo:
    out dx, al
    mov al, cl
    mul al
    shr ax, 6
    out dx, al
    jmp azul
verde:
    out dx, al
    out dx, al
    shr al, 1
azul:
    out dx, al
    inc cl
    jnz tinte

cuadro:
    mov word [bp+k], 59
pieza:
    mov si, [bp+k]              ; si = 0 pétalo, 4 estambre
    and si, 1
    shl si, 2
    mov word [bp+v], MEDIO
linea:
    mov cx, LADO
punto:
    mov [bp+s], cx
    mov al, [bp+v]
    imul al
    mov bh, al                  ; bh = v al cuadrado
    xor bl, bl
    test si, si
    jz pinta
    mov bl, 128
    cmp cl, PUNTA               ; el estambre es un hilo que se abre en la punta
    adc al, 0
    cmp al, 1
    ja near sigue
    cmp cl, PUNTA
    jb pinta
    mov bl, 255                 ; antera
pinta:
    fild word [bp+s]
    fidiv word [bp+si+paso]
    fsincos
    fld1
    fsubrp st1, st0
    fimul word [bp+si+radio]
    fxch st1
    fimul word [bp+si+radio]
    fild word [bp+v]
    fmul st0, st1
    fidiv word [bp+ancho]       ; z, y, x

    fild word [bp+k]
    fmul dword [bp+treinta]
    call rota                   ; el pétalo en su flor
    fiadd word [bp+base]
    fldl2e                      ; 1,44 radianes hacia afuera
    call rota
    fld st2
    fmul st0, st0
    fidiv word [bp+alza]        ; lo que se aleja, sube
    faddp st2, st0
    fild word [bp+f]
    fidiv word [bp+vuelta]
    fiadd word [bp+k]
    fmul dword [bp+quinto]
    call rota                   ; la flor alrededor del tallo: y, z, x

    fld st1                     ; cámara un poco en alto
    fidiv word [bp+camara]
    faddp st1, st0
    fild word [bp+lejos]        ; perspectiva
    fsub st0, st2
    fidivr word [bp+foco]
    fmul st1, st0
    fmulp st3, st0
    fistp word [bp+py]
    fist word [bp+pz]
    fld st0                     ; luz: de frente clara, de canto oscura, y más clara si está cerca
    fsub dword [bp+previo]
    fabs
    fimul word [bp+canto]
    fxch st1
    fst dword [bp+previo]
    fidiv word [bp+tres]
    fsubrp st1, st0
    fistp word [bp+luz]
    fistp word [bp+px]
    imul di, [bp+py], -320
    add di, [bp+px]

    mov al, [bp+luz]
    add al, 40
    cmp bh, 49                  ; filo del pétalo
    jb sinfilo
    add al, 18
sinfilo:
    mov ah, 52                  ; garganta en sombra
    sub ah, cl
    jbe afuera
    sub al, ah
afuera:
    cmp al, 1
    jge claro
    mov al, 1
claro:
    cmp al, 63
    jle listo
    mov al, 63
listo:
    or al, bl
    mov ah, [bp+pz]
    cmp cl, LADO                ; el primer paso solo deja lista la profundidad anterior
    je sigue
    call poner
sigue:
    dec cx
    jnz near punto
    dec word [bp+v]
    cmp word [bp+v], -9
    jne near linea
    dec word [bp+k]
    jns near pieza

    mov di, -3                  ; tallo: desde el centro hacia abajo, 7 columnas
tallo:
    mov al, 100
    mov ah, 0
columna:
    call poner
    inc di
    sub al, 5
    cmp al, 65
    ja columna
    add di, 313
    cmp di, 24000
    jb tallo

    mov dx, 3DAh                ; espera el retrazo vertical
espera:
    in al, dx
    test al, 8
    jz espera
    xor di, di                  ; a la pantalla, y de paso deja los dos búferes en cero
    mov cx, 64000
copia:
    xor ax, ax
    mov [gs:di], al
    xchg al, [fs:di]
    stosb
    loop copia
    inc word [bp+f]
    jmp near cuadro

poner:                          ; al color, ah profundidad, di lugar desde el centro
    add ah, 128
    cmp ah, [gs:di+CENTRO]
    jb tapado
    mov [gs:di+CENTRO], ah
    mov [fs:di+CENTRO], al
tapado:
    sub ah, 128
    ret

rota:                           ; ángulo, a, c, b  ->  c, a cos - b sen, a sen + b cos
    fsincos
    fld st0
    fmul st0, st3
    fld st2
    fmul st0, st6
    fsubp st1, st0
    fxch st3
    fmulp st2, st0
    fmulp st4, st0
    faddp st3, st0
    fxch st1
    ret

datos:
paso:    dw 51                  ; pétalo: medio círculo
radio:   dw 30
         dw 168                 ; estambre: arco corto de radio grande
         dw 95
ancho:   dw 37
base:    dw 9
alza:    dw 130
vuelta:  dw 40                  ; 40 cuadros de una flor a la siguiente, 200 por giro
camara:  dw 4
lejos:   dw 420
foco:    dw 330
canto:   dw 58
tres:    dw 3
treinta: dd 0.52359878
quinto:  dd 1.25663706

    db "1000-7 993-7 986-7 979-7 972-7"
    times 510-($-$$) db 0
    dw 0AA55h

absolute 7E00h                  ; variables, fuera del sector
k:      resw 1
v:      resw 1
s:      resw 1
f:      resw 1
px:     resw 1
py:     resw 1
pz:     resw 1
luz:    resw 1
previo: resd 1
