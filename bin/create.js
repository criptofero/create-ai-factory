#!/usr/bin/env node
// Copia la plantilla de la IA Factory a una carpeta nueva y deja el repo git listo.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createInterface } from 'node:readline/promises';
import { fileURLToPath } from 'node:url';

const PLANTILLA = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'template');
// npm elimina los .gitignore al publicar, por eso en la plantilla se llama "gitignore".
const RENOMBRAR = { gitignore: '.gitignore' };

function copiar(origen, destino, nombreProyecto) {
  fs.mkdirSync(destino, { recursive: true });
  for (const entrada of fs.readdirSync(origen, { withFileTypes: true })) {
    const desde = path.join(origen, entrada.name);
    const hacia = path.join(destino, RENOMBRAR[entrada.name] ?? entrada.name);
    if (entrada.isDirectory()) {
      copiar(desde, hacia, nombreProyecto);
    } else if (/\.(md|json)$/.test(entrada.name)) {
      fs.writeFileSync(hacia, fs.readFileSync(desde, 'utf8').replaceAll('{{NOMBRE}}', nombreProyecto));
    } else {
      fs.copyFileSync(desde, hacia);
    }
  }
}

function git(args, cwd) {
  return execFileSync('git', args, { cwd, stdio: 'pipe', encoding: 'utf8' });
}

async function main() {
  const args = process.argv.slice(2);
  const sinGit = args.includes('--sin-git');
  let destino = args.find((a) => !a.startsWith('--'));

  if (!destino) {
    const rl = createInterface({ input: process.stdin, output: process.stdout });
    destino = (await rl.question('Nombre de la carpeta del proyecto: ')).trim();
    rl.close();
  }
  if (!destino) {
    console.error('Falta el nombre de la carpeta. Uso: npx create-ai-factory mi-proyecto');
    process.exit(1);
  }

  const ruta = path.resolve(destino);
  const nombre = path.basename(ruta);
  if (fs.existsSync(ruta) && fs.readdirSync(ruta).some((f) => f !== '.git')) {
    console.error(`La carpeta ${ruta} no está vacía. Usa una carpeta nueva o vacía.`);
    process.exit(1);
  }

  copiar(PLANTILLA, ruta, nombre);
  console.log(`\n✔ IA Factory copiada en ${ruta}`);

  if (!sinGit) {
    try {
      if (!fs.existsSync(path.join(ruta, '.git'))) git(['init', '-b', 'main'], ruta);
      git(['add', '-A'], ruta);
      git(['commit', '-m', 'chore: base de la IA Factory'], ruta);
      console.log('✔ Repositorio git creado en la rama main con el primer commit');
    } catch (e) {
      console.log('⚠ No se pudo crear el commit inicial (¿git sin user.name/user.email?).');
      console.log('  Hazlo a mano antes de usar el conductor: git add -A && git commit -m "base"');
    }
  }

  console.log(`
Siguientes pasos:
  1. cd ${destino}
  2. Abre la carpeta en VS Code y una sesión de Claude Code.
  3. Ejecuta /iniciar-proyecto para definir el stack con el agente arquitecto.
  4. Ejecuta /planificar-mvp y luego: node factory/conductor/cli.mjs correr
`);
}

main();
