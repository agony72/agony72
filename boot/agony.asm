; Sector de arranque de 512 bytes. Sus primeros bytes son un salto y un lirio araña; el resto, este programa,
; que muestra el sector completo en hexadecimal (o sea, a sí mismo) y luego cuenta 1000, 993, 986... hasta 6.
;
;   qemu-system-i386 -drive format=raw,file=agony.img

bits 16
org 7C00h

    jmp near codigo
    incbin "lirio.bin"          ; el dibujo: cada cifra hexadecimal es un punto, 0 oscuro y F claro

codigo:
    xor ax, ax
    mov ds, ax
    mov ss, ax
    mov sp, 7C00h
    mov al, 3                   ; texto de 80 columnas
    int 10h
    mov ax, 1112h               ; letra de 8x8: caben 50 filas
    xor bx, bx
    int 10h
    mov ah, 1                   ; sin cursor
    mov cx, 2000h
    int 10h
    push 0B800h
    pop es
    cld

    mov si, 7C00h
    mov di, 1008                ; fila 6, columna 24
    mov dx, 32
fila:
    mov cx, 16
octeto:
    lodsb
    push ax
    shr al, 4
    call cifra
    pop ax
    and al, 15
    call cifra
    loop octeto
    add di, 96
    dec dx
    jnz fila

    mov ax, 1000
cuenta:
    push ax
    mov di, 6642                ; fila 41, última cifra en la columna 41
    mov bx, 10
digito:
    xor dx, dx
    div bx
    add dx, 0C30h               ; '0' en rojo claro
    mov [es:di], dx
    sub di, 2
    test ax, ax
    jnz digito
    mov word [es:di], 0C20h     ; borra la cifra que sobra al acortarse el número
    mov ah, 86h                 ; espera 0,12 s
    mov cx, 1
    mov dx, 0D4C0h
    int 15h
    pop ax
    sub ax, 7
    jnc cuenta
fin:
    hlt
    jmp fin

cifra:                          ; AL de 0 a 15 -> la escribe con el color de su valor
    mov ah, al
    shr al, 2
    mov bx, colores
    xlatb
    xchg al, ah
    cmp al, 10
    sbb al, 69h
    das
    stosw
    ret

colores:
    db 8, 4, 0Ch, 0Fh           ; gris, rojo, rojo claro, blanco

    dw 0AA55h                   ; firma que busca la BIOS
