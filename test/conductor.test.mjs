// Prueba el conductor de punta a punta con agentes simulados: git real, puertas reales, cero tokens.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const RAIZ_PAQUETE = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const { Conductor, cargarConfig } = await import(
  new URL('../template/factory/conductor/conductor.mjs', import.meta.url).href
);

Object.assign(process.env, {
  GIT_AUTHOR_NAME: 'Prueba',
  GIT_AUTHOR_EMAIL: 'prueba@example.com',
  GIT_COMMITTER_NAME: 'Prueba',
  GIT_COMMITTER_EMAIL: 'prueba@example.com',
});

const git = (args, cwd) => execFileSync('git', args, { cwd, encoding: 'utf8' }).trim();

function proyectoNuevo() {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'factory-'));
  const raiz = path.join(base, 'proyecto');
  execFileSync(process.execPath, [path.join(RAIZ_PAQUETE, 'bin', 'create.js'), raiz], { encoding: 'utf8' });
  // Puerta real: falla si algún archivo de src/ contiene la palabra ROMPER.
  fs.writeFileSync(
    path.join(raiz, 'check.mjs'),
    "import fs from 'node:fs';\nconst d='src';\nconst malos=fs.existsSync(d)?fs.readdirSync(d,{recursive:true}).filter(f=>{const p=d+'/'+f;return fs.statSync(p).isFile()&&fs.readFileSync(p,'utf8').includes('ROMPER')}):[];\nif(malos.length){console.error('ROMPER en '+malos);process.exit(1)}\n",
  );
  git(['add', '-A'], raiz);
  git(['commit', '-m', 'puerta de prueba'], raiz);
  const { config, riesgo } = cargarConfig(raiz);
  config.puertas = [{ nombre: 'check', comando: 'node check.mjs' }];
  return { raiz, config, riesgo };
}

// comportamiento[id] = { modulos, depende_de, preguntas, archivo, romperVeces, rechazarVeces, siempreRomper }
function runnerFalso(comportamiento = {}) {
  const llamadas = [];
  let enCurso = 0;
  let maxSimultaneas = 0;
  const contadores = {};
  const runner = async ({ agente, prompt, cwd }) => {
    const id = prompt.match(/T-\d{3}/)[0];
    const c = comportamiento[id] ?? {};
    llamadas.push({ agente, id, t: Date.now() });
    enCurso++;
    maxSimultaneas = Math.max(maxSimultaneas, enCurso);
    await new Promise((r) => setTimeout(r, 40));
    enCurso--;
    const clave = `${id}:${agente}`;
    contadores[clave] = (contadores[clave] ?? 0) + 1;
    const n = contadores[clave];
    let texto;
    if (agente === 'spec-writer') {
      const preguntas = n === 1 ? (c.preguntas ?? []) : [];
      texto = `# Spec ${id} — prueba\n\n## Objetivo\nx\n\n\`\`\`json\n${JSON.stringify({ modulos: c.modulos ?? [`src/${id}.txt`], depende_de: c.depende_de ?? [], preguntas })}\n\`\`\``;
    } else if (agente === 'builder') {
      const archivo = path.join(cwd, c.archivo ?? `src/${id}.txt`);
      fs.mkdirSync(path.dirname(archivo), { recursive: true });
      const romper = c.siempreRomper || n <= (c.romperVeces ?? 0);
      fs.writeFileSync(archivo, romper ? 'ROMPER\n' : `hecho ${id} intento ${n}\n`);
      texto = 'Listo.\n```json\n{"estado": "listo", "motivo": ""}\n```';
    } else if (agente.startsWith('revisor-')) {
      const rechaza = agente === 'revisor-codigo' && n <= (c.rechazarVeces ?? 0);
      texto = JSON.stringify(rechaza ? { aprobado: false, hallazgos: [{ gravedad: 'media', archivo: 'src', detalle: 'falta algo' }] } : { aprobado: true, hallazgos: [] });
    } else if (agente === 'approver') {
      texto = JSON.stringify({ decision: 'corregir', instrucciones: ['1. agrega lo que falta'] });
    } else if (agente === 'clasificador-riesgo') {
      texto = JSON.stringify({ nivel: 'menor', motivo: 'archivo aislado' });
    }
    return { ok: true, texto, costoUsd: 0.01, tokens: { entrada: 10, salida: 5 } };
  };
  return { runner, llamadas, get maxSimultaneas() { return maxSimultaneas; } };
}

function crearConductor(proyecto, falso) {
  return new Conductor({ ...proyecto, runner: falso.runner, salida: () => {} });
}

const fin = (llamadas, id, agente) => llamadas.filter((l) => l.id === id && l.agente === agente).at(-1)?.t;
const inicio = (llamadas, id, agente) => llamadas.find((l) => l.id === id && l.agente === agente)?.t;

test('una tarea recorre todo el pipeline y se fusiona en main', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso();
  const c = crearConductor(p, f);
  c.nueva({ texto: 'crear archivo' });
  await c.correr();

  const t = c.almacen.leer('T-001');
  assert.equal(t.estado, 'fusionada', t.motivo);
  assert.ok(fs.existsSync(path.join(p.raiz, 'src', 'T-001.txt')), 'el cambio está en main');
  assert.ok(!fs.existsSync(c.carril('T-001')), 'el worktree se eliminó');
  assert.deepEqual(
    f.llamadas.map((l) => l.agente),
    ['spec-writer', 'builder', 'revisor-seguridad', 'revisor-codigo', 'clasificador-riesgo'],
  );
  assert.ok(!f.llamadas.some((l) => l.agente === 'revisor-ux'), 'sin cambios de frontend no se lanza revisor UX');
  assert.ok(!f.llamadas.some((l) => l.agente === 'approver'), 'si todos aprueban no se gasta en el approver');
  assert.ok(t.costo_usd > 0 && t.historial.some((h) => h.paso === 'puerta:check' && h.ok));
});

test('respeta dependencias y corre en paralelo lo independiente', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso();
  const c = crearConductor(p, f);
  c.nueva({ texto: 'base' });
  c.nueva({ texto: 'depende de la base', depende_de: ['T-001'] });
  c.nueva({ texto: 'independiente' });
  await c.correr();

  for (const id of ['T-001', 'T-002', 'T-003']) assert.equal(c.almacen.leer(id).estado, 'fusionada');
  assert.ok(inicio(f.llamadas, 'T-002', 'spec-writer') > fin(f.llamadas, 'T-001', 'clasificador-riesgo'), 'T-002 empezó después de fusionarse T-001');
  assert.ok(f.maxSimultaneas > 1, 'T-001 y T-003 corrieron a la vez');
});

test('dos tareas que tocan los mismos módulos no construyen a la vez', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso({
    'T-001': { modulos: ['src/compartido'], archivo: 'src/compartido/a.txt' },
    'T-002': { modulos: ['src/compartido'], archivo: 'src/compartido/b.txt' },
  });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'a' });
  c.nueva({ texto: 'b' });
  await c.correr();

  assert.equal(c.almacen.leer('T-001').estado, 'fusionada');
  assert.equal(c.almacen.leer('T-002').estado, 'fusionada');
  const [primera, segunda] = ['T-001', 'T-002'].sort((a, b) => inicio(f.llamadas, a, 'builder') - inicio(f.llamadas, b, 'builder'));
  assert.ok(inicio(f.llamadas, segunda, 'builder') > fin(f.llamadas, primera, 'clasificador-riesgo'));
});

test('si fallan las puertas vuelve al builder con el error', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso({ 'T-001': { romperVeces: 1 } });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'x' });
  await c.correr();

  const t = c.almacen.leer('T-001');
  assert.equal(t.estado, 'fusionada');
  assert.equal(t.vueltas, 1);
  assert.equal(f.llamadas.filter((l) => l.agente === 'builder').length, 2);
});

test('un rechazo del revisor pasa por el approver y vuelve al builder', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso({ 'T-001': { rechazarVeces: 1 } });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'x' });
  await c.correr();

  assert.equal(c.almacen.leer('T-001').estado, 'fusionada');
  assert.equal(f.llamadas.filter((l) => l.agente === 'approver').length, 1);
  assert.equal(f.llamadas.filter((l) => l.agente === 'builder').length, 2);
});

test('se detiene al superar el máximo de vueltas', async () => {
  const p = proyectoNuevo();
  p.config.max_vueltas = 2;
  const f = runnerFalso({ 'T-001': { siempreRomper: true } });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'x' });
  await c.correr();

  const t = c.almacen.leer('T-001');
  assert.equal(t.estado, 'detenida');
  assert.match(t.motivo, /vueltas/);
  assert.equal(f.llamadas.filter((l) => l.agente === 'builder').length, 3);
});

test('un cambio en ruta crítica espera aprobación humana', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso({ 'T-001': { archivo: 'src/auth/login.txt', modulos: ['src/auth'] } });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'login' });
  await c.correr();

  assert.equal(c.almacen.leer('T-001').estado, 'esperando_aprobacion');
  assert.ok(!fs.existsSync(path.join(p.raiz, 'src', 'auth', 'login.txt')), 'no llegó a main sin aprobación');
  assert.ok(!f.llamadas.some((l) => l.agente === 'clasificador-riesgo'), 'las reglas decidieron sin gastar tokens');

  await c.aprobar('T-001');
  assert.equal(c.almacen.leer('T-001').estado, 'fusionada');
  assert.ok(fs.existsSync(path.join(p.raiz, 'src', 'auth', 'login.txt')));
});

test('las preguntas de la spec detienen la tarea hasta que el humano responde', async () => {
  const p = proyectoNuevo();
  const f = runnerFalso({ 'T-001': { preguntas: ['¿Incluye el día final?'] } });
  const c = crearConductor(p, f);
  c.nueva({ texto: 'filtro por fecha' });
  await c.correr();
  assert.equal(c.almacen.leer('T-001').estado, 'esperando_humano');
  assert.ok(!f.llamadas.some((l) => l.agente === 'builder'));

  c.responder('T-001', 'Sí, incluye el día final');
  await c.correr();
  assert.equal(c.almacen.leer('T-001').estado, 'fusionada');
  assert.match(c.almacen.leerArchivo('T-001', 'tarea.md'), /incluye el día final/);
});

test('un error repetido con la misma huella no crea tareas nuevas', () => {
  const p = proyectoNuevo();
  const c = crearConductor(p, runnerFalso());
  const a = c.nueva({ texto: 'TypeError en /pago', origen: 'error', huella: 'abc123' });
  const b = c.nueva({ texto: 'TypeError en /pago otra vez', origen: 'error', huella: 'abc123' });
  assert.equal(a.id, b.id);
  assert.equal(b.duplicada, true);
  assert.equal(c.almacen.leer(a.id).ocurrencias, 2);
  assert.equal(c.almacen.ids().length, 1);
});
