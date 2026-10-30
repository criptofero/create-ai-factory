#!/usr/bin/env node
// Entrada de la IA Factory. Uso: node factory/conductor/cli.mjs <comando> [...]
import fs from 'node:fs';
import path from 'node:path';
import { Conductor, cargarConfig } from './conductor.mjs';
import { crearRunnerClaude } from './runner.mjs';

const AYUDA = `IA Factory — comandos

  nueva "<pedido>" [--depende T-001,T-002]       Crea una tarea
  nueva --archivo error.log --origen error [--huella <id>]
                                                  Crea una tarea desde un log de error (deduplica por huella)
  correr                                          Procesa la cola hasta que no quede nada que avanzar
  estado [T-001]                                  Tabla de tareas, o el detalle de una
  responder T-001 "<respuesta>"                   Responde las preguntas de una tarea en espera
  aprobar T-001                                   Fusiona una tarea de riesgo crítico
  rechazar T-001 "<motivo>"                       Devuelve una tarea crítica al builder
  reintentar T-001                                Reanuda una tarea detenida
  descartar T-001                                 Descarta una tarea y borra su rama`;

function buscarRaiz(desde) {
  let dir = path.resolve(desde);
  for (;;) {
    if (fs.existsSync(path.join(dir, 'factory', 'config.json'))) return dir;
    const padre = path.dirname(dir);
    if (padre === dir) throw new Error('No se encontró factory/config.json. Ejecuta esto dentro de un proyecto de la IA Factory.');
    dir = padre;
  }
}

function opciones(args) {
  const posicionales = [];
  const flags = {};
  for (let i = 0; i < args.length; i++) {
    if (args[i].startsWith('--')) flags[args[i].slice(2)] = args[i + 1]?.startsWith('--') ? true : (args[++i] ?? true);
    else posicionales.push(args[i]);
  }
  return { posicionales, flags };
}

async function main() {
  const [comando, ...resto] = process.argv.slice(2);
  if (!comando || comando === 'ayuda' || comando === '--help') {
    console.log(AYUDA);
    return;
  }
  const raiz = buscarRaiz(process.cwd());
  const { config, riesgo } = cargarConfig(raiz);
  const conductor = new Conductor({ raiz, runner: crearRunnerClaude(), config, riesgo });
  const { posicionales, flags } = opciones(resto);
  const [id, ...texto] = posicionales;

  switch (comando) {
    case 'nueva': {
      const pedido = flags.archivo ? fs.readFileSync(flags.archivo, 'utf8') : posicionales.join(' ');
      if (!pedido.trim()) throw new Error('Falta el pedido de la tarea');
      const depende_de = typeof flags.depende === 'string' ? flags.depende.split(',').map((d) => d.trim()).filter(Boolean) : [];
      conductor.nueva({ texto: pedido.trim(), origen: flags.origen ?? 'tarea', depende_de, huella: flags.huella ?? null });
      break;
    }
    case 'correr':
      await conductor.correr();
      console.log(`\n${conductor.estado()}`);
      break;
    case 'estado':
      console.log(conductor.estado(id));
      break;
    case 'responder':
      conductor.responder(id, texto.join(' '));
      break;
    case 'aprobar':
      await conductor.aprobar(id);
      break;
    case 'rechazar':
      conductor.rechazar(id, texto.join(' ') || 'sin motivo');
      break;
    case 'reintentar':
      conductor.reintentar(id);
      break;
    case 'descartar':
      conductor.descartar(id);
      break;
    default:
      console.log(AYUDA);
      process.exitCode = 1;
  }
}

main().catch((e) => {
  console.error(`Error: ${e.message}`);
  process.exitCode = 1;
});
