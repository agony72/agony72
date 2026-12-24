// Arranca boot/agony.img en v86 (https://github.com/copy/v86), un PC emulado en JavaScript con BIOS real, y guarda la
// memoria de video después de cada cuadro. Necesita el paquete v86 y las dos imágenes de su carpeta bios:
//
//   npm install v86
//   node scripts/capturar.mjs carpeta-de-bios cuadros.bin
//   python scripts/sector.py cuadros.bin

import fs from "node:fs";
import { V86 } from "v86/build/libv86-debug.mjs";

const [bios, salida] = process.argv.slice(2);
const leer = (ruta) => new Uint8Array(fs.readFileSync(ruta)).buffer;
const disquete = new Uint8Array(1474560);
disquete.set(fs.readFileSync(new URL("../boot/agony.img", import.meta.url)));

const CUADRO = 0x7e06; // variable f del programa: sube uno por cada cuadro terminado
const LARGO = 320 * 200;
const FALTAN = 40;

const pc = new V86({
  wasm_path: new URL("v86-debug.wasm", import.meta.resolve("v86/build/libv86-debug.mjs")).pathname.replace(/^\/(\w:)/, "$1"),
  bios: { buffer: leer(`${bios}/seabios.bin`) },
  vga_bios: { buffer: leer(`${bios}/vgabios.bin`) },
  fda: { buffer: disquete.buffer },
  boot_order: 0x321,
  memory_size: 16 << 20,
  vga_memory_size: 2 << 20,
  autostart: true,
  log_level: 0,
});

const cuadros = [];
let anterior = 0;
setInterval(() => {
  const vga = pc.v86?.cpu.devices.vga;
  if (!vga) return;
  vga.port_3DA_value ^= 8; // sin pantalla nadie marca el retrazo vertical
  const [bajo, alto] = pc.read_memory(CUADRO, 2);
  const actual = bajo | (alto << 8);
  if (actual === anterior) return;
  if (cuadros.length && actual !== anterior + 1) throw new Error("se perdió un cuadro");
  anterior = actual;
  const pixeles = Buffer.alloc(LARGO);
  for (let i = 0; i < LARGO; i++) pixeles[i] = vga.vga_memory[((i & 3) << 16) | (i & ~3)];
  cuadros.push(pixeles);
  if (cuadros.length === FALTAN) {
    fs.writeFileSync(salida, Buffer.concat(cuadros));
    process.exit(0);
  }
}, 4);
