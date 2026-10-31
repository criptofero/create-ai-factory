// El conductor de la IA Factory: código determinista que mueve cada tarea por el pipeline.
// Los agentes no hablan entre sí; el conductor les pasa archivos y lee sus entregas.
import fs from 'node:fs';
import path from 'node:path';
import { Almacen, TERMINALES } from './almacen.mjs';
import { clasificarPorReglas } from './riesgo.mjs';
import * as prompts from './prompts.mjs';
import { ahora, cola, coincide, ejecutarShell, extraerJson, git, gitSeguro, modulosSeCruzan, quitarBloqueMeta } from './util.mjs';

class DetenerTarea extends Error {}

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

export function cargarConfig(raiz) {
  const leer = (f) => JSON.parse(fs.readFileSync(path.join(raiz, 'factory', f), 'utf8'));
  return { config: leer('config.json'), riesgo: leer('riesgo.json') };
}

export class Conductor {
  constructor({ raiz, runner, config, riesgo, salida = console.log }) {
    this.raiz = raiz;
    this.runner = runner;
    this.cfg = config;
    this.riesgo = riesgo;
    this.salida = salida;
    this.almacen = new Almacen(raiz);
    this.principal = config.rama_principal ?? 'main';
    this.activas = new Map();
    this.cadena = Promise.resolve();
  }

  // ---------- utilidades de estado ----------

  log(id, mensaje) {
    this.almacen.log(id, mensaje);
    this.salida(`[${id}] ${mensaje}`);
  }

  actualizar(id, cambios) {
    return this.almacen.guardar({ ...this.almacen.leer(id), ...cambios });
  }

  volver(id, correcciones) {
    const t = this.almacen.leer(id);
    this.actualizar(id, { vueltas: t.vueltas + 1, correcciones });
    this.log(id, `Vuelve al builder (vuelta ${t.vueltas + 1}): ${correcciones.split('\n')[0]}`);
  }

  carril(id) {
    return path.join(path.dirname(this.raiz), `${path.basename(this.raiz)}.carriles`, id);
  }

  // ---------- comandos ----------

  nueva(opciones) {
    const r = this.almacen.crear(opciones);
    if (r.duplicada) this.salida(`Error ya registrado en ${r.id}: se sumó la ocurrencia, no se creó tarea nueva.`);
    else this.salida(`Creada ${r.id}`);
    return r;
  }

  responder(id, texto) {
    const t = this.almacen.leer(id);
    if (t.estado !== 'esperando_humano') throw new Error(`${id} no está esperando respuesta (estado: ${t.estado})`);
    fs.appendFileSync(this.almacen.ruta(id, 'tarea.md'), `\n## Respuesta del humano (${ahora()})\n${texto}\n`);
    if (t.volver_a === 'spec_lista') {
      this.actualizar(id, { estado: 'spec_lista', motivo: null, correcciones: `Respuesta del humano: ${texto}` });
    } else {
      this.actualizar(id, { estado: 'en_cola', motivo: null, preguntas: [] });
    }
    this.log(id, 'Respuesta registrada; vuelve a la cola');
  }

  async aprobar(id) {
    const t = this.almacen.leer(id);
    if (t.estado !== 'esperando_aprobacion') throw new Error(`${id} no está esperando aprobación (estado: ${t.estado})`);
    this.log(id, 'Aprobada por el humano');
    await this.enExclusiva(() => this.fusionar(id));
  }

  rechazar(id, motivo) {
    const t = this.almacen.leer(id);
    if (t.estado !== 'esperando_aprobacion') throw new Error(`${id} no está esperando aprobación (estado: ${t.estado})`);
    this.volver(id, `El humano rechazó el cambio: ${motivo}`);
    this.actualizar(id, { estado: 'spec_lista', motivo: null });
  }

  reintentar(id) {
    const t = this.almacen.leer(id);
    if (t.estado !== 'detenida') throw new Error(`${id} no está detenida (estado: ${t.estado})`);
    const tieneSpec = fs.existsSync(this.almacen.ruta(id, 'spec.md'));
    this.actualizar(id, { estado: tieneSpec ? 'spec_lista' : 'en_cola', vueltas: 0, motivo: null, costo_base: t.costo_usd });
    this.log(id, 'Reintento: contador de vueltas y presupuesto reiniciados');
  }

  descartar(id) {
    const t = this.almacen.leer(id);
    this.limpiarCarril(t);
    this.actualizar(id, { estado: 'descartada', motivo: 'Descartada por el humano' });
    this.log(id, 'Descartada');
  }

  // ---------- planificador ----------

  recuperar() {
    for (const t of this.almacen.listar()) {
      if (t.estado === 'escribiendo_spec') this.actualizar(t.id, { estado: 'en_cola' });
      if (t.estado === 'construyendo') this.actualizar(t.id, { estado: 'spec_lista' });
    }
  }

  dependencias(t) {
    const pendientes = [];
    for (const dep of t.depende_de) {
      const d = this.almacen.leer(dep);
      if (d.estado === 'descartada') return { fallo: dep, pendientes };
      if (d.estado !== 'fusionada') pendientes.push(dep);
    }
    return { fallo: null, pendientes };
  }

  // Una tarea con módulos en uso por otra que aún no está en main debe esperar.
  choqueDeModulos(t, tareas) {
    return tareas.find(
      (o) => o.id !== t.id && ['construyendo', 'esperando_aprobacion', 'esperando_fusion'].includes(o.estado) && modulosSeCruzan(t.modulos, o.modulos),
    );
  }

  esperaPor(t, motivo) {
    if (t.motivo !== motivo) this.actualizar(t.id, { motivo });
  }

  lanzar(id, trabajo) {
    const p = trabajo()
      .catch((e) => {
        const motivo = e instanceof DetenerTarea ? e.message : `Error inesperado: ${e.message}`;
        this.actualizar(id, { estado: 'detenida', motivo });
        this.log(id, `Detenida: ${motivo}`);
      })
      .finally(() => this.activas.delete(id));
    this.activas.set(id, p);
  }

  async correr() {
    this.recuperar();
    let avisoPresupuesto = false;
    const fusionesIntentadas = new Set();
    for (;;) {
      const tareas = this.almacen.listar();
      const diarioAgotado = this.almacen.costoDelDia() >= this.cfg.presupuesto_usd_diario;
      if (diarioAgotado && !avisoPresupuesto) {
        this.salida(`Presupuesto diario agotado (US$ ${this.cfg.presupuesto_usd_diario}). No se inician pasos nuevos hoy.`);
        avisoPresupuesto = true;
      }

      for (const t of diarioAgotado ? [] : tareas) {
        if (this.activas.size >= this.cfg.max_carriles) break;
        if (this.activas.has(t.id)) continue;

        if (t.estado === 'en_cola' || t.estado === 'bloqueada') {
          const { fallo, pendientes } = this.dependencias(t);
          if (fallo) {
            this.esperaPor(t, `La dependencia ${fallo} fue descartada: revisa o descarta esta tarea`);
            continue;
          }
          if (pendientes.length) {
            if (t.estado !== 'bloqueada') this.actualizar(t.id, { estado: 'bloqueada' });
            this.esperaPor(this.almacen.leer(t.id), `Espera a que se fusione ${pendientes.join(', ')}`);
            continue;
          }
          this.actualizar(t.id, { estado: 'escribiendo_spec', paso: 'spec-writer', motivo: null });
          this.lanzar(t.id, () => this.faseSpec(t.id));
        } else if (t.estado === 'spec_lista') {
          const { pendientes } = this.dependencias(t);
          if (pendientes.length) {
            this.esperaPor(t, `Espera a que se fusione ${pendientes.join(', ')}`);
            continue;
          }
          const choque = this.choqueDeModulos(t, this.almacen.listar());
          if (choque) {
            this.esperaPor(t, `Espera: ${choque.id} está tocando los mismos módulos`);
            continue;
          }
          this.actualizar(t.id, { estado: 'construyendo', motivo: null });
          this.lanzar(t.id, () => this.faseConstruccion(t.id));
        } else if (t.estado === 'esperando_fusion' && !fusionesIntentadas.has(t.id)) {
          fusionesIntentadas.add(t.id);
          this.lanzar(t.id, () => this.enExclusiva(() => this.fusionar(t.id)));
        }
      }

      if (this.activas.size === 0) break;
      await Promise.race(this.activas.values());
    }
    return this.almacen.listar();
  }

  // ---------- pasos ----------

  async ejecutarPaso(id, agente, prompt, cwd) {
    const t = this.almacen.leer(id);
    const restante = this.cfg.presupuesto_usd_por_tarea - (t.costo_usd - (t.costo_base ?? 0));
    if (restante <= 0) throw new DetenerTarea('Presupuesto de la tarea agotado');
    const a = this.cfg.agentes[agente] ?? {};
    const inicio = ahora();
    this.log(id, `→ ${agente}`);
    const r = await this.runner({
      agente,
      modelo: a.modelo,
      prompt,
      cwd,
      herramientas: a.herramientas,
      prohibidas: a.prohibidas,
      presupuestoUsd: restante,
      timeoutMs: this.cfg.timeout_minutos_por_paso * 60_000,
    });
    const actual = this.almacen.leer(id);
    actual.costo_usd += r.costoUsd ?? 0;
    actual.historial.push({ paso: agente, inicio, fin: ahora(), ok: r.ok, costo_usd: r.costoUsd ?? 0, tokens: r.tokens ?? null });
    this.almacen.guardar(actual);
    this.log(id, `← ${agente} ${r.ok ? 'ok' : 'FALLÓ'} (US$ ${(r.costoUsd ?? 0).toFixed(4)})`);
    if (!r.ok) throw new DetenerTarea(`El agente ${agente} falló: ${(r.texto ?? '').slice(0, 500)}`);
    return r.texto;
  }

  creaCiclo(id, deps) {
    const visitar = (actual, vistos) => {
      if (actual === id) return true;
      if (vistos.has(actual) || !this.almacen.existe(actual)) return false;
      vistos.add(actual);
      return this.almacen.leer(actual).depende_de.some((d) => visitar(d, vistos));
    };
    return deps.filter((d) => visitar(d, new Set()));
  }

  async faseSpec(id) {
    const t = this.almacen.leer(id);
    const abiertas = this.almacen
      .listar()
      .filter((o) => o.id !== id && !TERMINALES.includes(o.estado))
      .map((o) => ({
        id: o.id,
        estado: o.estado,
        modulos: o.modulos,
        pedido: (this.almacen.leerArchivo(o.id, 'tarea.md').split('## Pedido\n')[1] ?? '').split('\n')[0].slice(0, 120),
      }));
    const texto = await this.ejecutarPaso(id, 'spec-writer', prompts.spec({ id, tarea: this.almacen.leerArchivo(id, 'tarea.md'), abiertas }), this.raiz);

    const meta = extraerJson(texto);
    if (!meta || !Array.isArray(meta.modulos)) throw new DetenerTarea('La spec no trae el bloque JSON de metadatos (modulos, depende_de, preguntas)');
    this.almacen.escribir(id, 'spec.md', `${quitarBloqueMeta(texto)}\n`);

    let nuevas = (meta.depende_de ?? []).filter((d) => d !== id && this.almacen.existe(d) && !t.depende_de.includes(d));
    const ciclicas = this.creaCiclo(id, nuevas);
    if (ciclicas.length) this.log(id, `Se ignoran dependencias que crearían un ciclo: ${ciclicas.join(', ')}`);
    nuevas = nuevas.filter((d) => !ciclicas.includes(d));
    const depende_de = [...t.depende_de, ...nuevas];

    const preguntas = (meta.preguntas ?? []).filter(Boolean);
    if (preguntas.length) {
      this.almacen.escribir(id, 'preguntas.md', `# Preguntas de ${id}\n\n${preguntas.map((p, i) => `${i + 1}. ${p}`).join('\n')}\n`);
      this.actualizar(id, { estado: 'esperando_humano', paso: 'spec-writer', motivo: 'La spec tiene preguntas', preguntas, volver_a: 'en_cola', depende_de, modulos: meta.modulos });
      this.log(id, `Esperando respuesta del humano (${preguntas.length} preguntas)`);
      return;
    }
    this.actualizar(id, { estado: 'spec_lista', paso: null, depende_de, modulos: meta.modulos });
    this.log(id, `Spec lista · módulos: ${meta.modulos.join(', ') || '—'}`);
  }

  prepararCarril(id) {
    const rama = `factory/${id}`;
    const wt = this.carril(id);
    if (!fs.existsSync(wt)) {
      fs.mkdirSync(path.dirname(wt), { recursive: true });
      const existeRama = gitSeguro(['rev-parse', '--verify', rama], this.raiz).ok;
      git(existeRama ? ['worktree', 'add', wt, rama] : ['worktree', 'add', '-b', rama, wt, this.principal], this.raiz);
    }
    this.actualizar(id, { rama, worktree: wt });
    return { rama, wt };
  }

  limpiarCarril(t) {
    if (t.worktree && fs.existsSync(t.worktree)) gitSeguro(['worktree', 'remove', '--force', t.worktree], this.raiz);
    if (t.rama) gitSeguro(['branch', '-D', t.rama], this.raiz);
  }

  commitPendiente(id, wt) {
    if (git(['status', '--porcelain'], wt)) {
      git(['add', '-A'], wt);
      git(['commit', '-m', `${id}: cambios del builder`], wt);
    }
  }

  cambios(wt) {
    const archivos = git(['diff', '--name-only', `${this.principal}...HEAD`], wt).split('\n').filter(Boolean);
    const lineas = git(['diff', '--numstat', `${this.principal}...HEAD`], wt)
      .split('\n')
      .filter(Boolean)
      .reduce((s, l) => {
        const [mas, menos] = l.split('\t');
        return s + (Number(mas) || 0) + (Number(menos) || 0);
      }, 0);
    return { archivos, lineas };
  }

  diff(wt) {
    const completo = git(['diff', `${this.principal}...HEAD`], wt);
    const max = this.cfg.max_caracteres_diff_en_prompt;
    return completo.length > max ? { diff: completo.slice(0, max), truncado: true } : { diff: completo, truncado: false };
  }

  async faseConstruccion(id) {
    const { rama, wt } = this.prepararCarril(id);
    const spec = this.almacen.leerArchivo(id, 'spec.md');

    for (;;) {
      const t = this.almacen.leer(id);
      if (t.vueltas > this.cfg.max_vueltas) {
        throw new DetenerTarea(`Superó ${this.cfg.max_vueltas} vueltas de corrección. Última: ${(t.correcciones ?? '').split('\n')[0]}`);
      }

      this.actualizar(id, { paso: 'builder' });
      const textoBuilder = await this.ejecutarPaso(id, 'builder', prompts.builder({ id, spec, rama, correcciones: t.correcciones }), wt);
      const entrega = extraerJson(textoBuilder);
      if (entrega?.estado === 'bloqueado') {
        this.actualizar(id, { estado: 'esperando_humano', paso: 'builder', motivo: entrega.motivo || 'El builder no pudo continuar', volver_a: 'spec_lista' });
        this.log(id, `Builder bloqueado: ${entrega.motivo}`);
        return;
      }
      this.commitPendiente(id, wt);
      this.actualizar(id, { correcciones: null });

      const { archivos } = this.cambios(wt);
      if (!archivos.length) {
        this.volver(id, 'No hay cambios en la rama respecto a main. Implementa la spec y haz commit.');
        continue;
      }

      const puertas = await this.puertas(id, wt);
      if (!puertas.ok) {
        this.volver(id, `Fallaron las puertas deterministas. Corrige sin tocar los tests existentes:\n${puertas.detalle}`);
        continue;
      }

      const revision = await this.revisar(id, spec, wt, archivos);
      if (!revision.ok) {
        this.volver(id, `Los revisores pidieron correcciones:\n${revision.instrucciones}`);
        continue;
      }

      const resultado = await this.enExclusiva(() => this.integrar(id, wt, spec));
      if (resultado === 'corregir') {
        this.actualizar(id, { estado: 'construyendo' });
        continue;
      }
      return;
    }
  }

  async puertas(id, wt) {
    this.actualizar(id, { paso: 'puertas' });
    if (!this.cfg.puertas.length) {
      this.log(id, 'AVISO: no hay puertas configuradas (ejecuta /iniciar-proyecto). Se continúa sin verificación determinista.');
      return { ok: true };
    }
    for (const p of this.cfg.puertas) {
      const inicio = ahora();
      const r = await ejecutarShell(p.comando, wt, this.cfg.timeout_minutos_por_paso * 60_000);
      fs.appendFileSync(this.almacen.ruta(id, 'puertas.log'), `\n== ${inicio} ${p.nombre}: ${p.comando} → ${r.ok ? 'ok' : 'FALLÓ'}\n${r.salida}\n`);
      const t = this.almacen.leer(id);
      t.historial.push({ paso: `puerta:${p.nombre}`, inicio, fin: ahora(), ok: r.ok, costo_usd: 0, tokens: null });
      this.almacen.guardar(t);
      if (!r.ok) {
        this.log(id, `Puerta ${p.nombre} FALLÓ`);
        return { ok: false, detalle: `${p.nombre} (\`${p.comando}\`):\n${cola(r.salida)}` };
      }
    }
    this.log(id, 'Puertas ok');
    return { ok: true };
  }

  async revisar(id, spec, wt, archivos) {
    this.actualizar(id, { paso: 'revisores' });
    const vuelta = this.almacen.leer(id).vueltas;
    const { diff, truncado } = this.diff(wt);
    const elegidos = Object.entries(this.cfg.revisores)
      .filter(([, r]) => r.siempre || archivos.some((a) => coincide(a, r.rutas ?? [])))
      .map(([nombre]) => nombre);
    this.log(id, `Revisores: ${elegidos.join(', ')}`);

    const veredictos = await Promise.all(
      elegidos.map(async (nombre) => {
        const texto = await this.ejecutarPaso(id, nombre, prompts.revisor({ id, spec, diff, truncado, principal: this.principal }), wt);
        const v = extraerJson(texto);
        if (!v || typeof v.aprobado !== 'boolean') throw new DetenerTarea(`${nombre} no entregó un veredicto JSON válido`);
        this.almacen.escribir(id, `revisiones/v${vuelta}-${nombre}.json`, v);
        return { revisor: nombre, ...v };
      }),
    );

    if (veredictos.every((v) => v.aprobado)) {
      this.log(id, 'Todos los revisores aprobaron');
      return { ok: true };
    }

    this.actualizar(id, { paso: 'approver' });
    const texto = await this.ejecutarPaso(id, 'approver', prompts.approver({ id, spec, veredictos }), wt);
    const decision = extraerJson(texto);
    if (!decision || !['aprobar', 'corregir'].includes(decision.decision)) throw new DetenerTarea('El approver no entregó una decisión JSON válida');
    this.almacen.escribir(id, `revisiones/v${vuelta}-approver.json`, decision);
    if (decision.decision === 'aprobar') {
      this.log(id, 'El approver descartó los rechazos como falsos positivos');
      return { ok: true };
    }
    return { ok: false, instrucciones: (decision.instrucciones ?? []).join('\n') };
  }

  // Integración y fusión van de a una (en este proceso y entre procesos) para que main no cambie a mitad de camino.
  async enExclusiva(trabajo) {
    const previo = this.cadena;
    let liberar;
    this.cadena = new Promise((r) => (liberar = r));
    await previo;
    const candado = path.join(this.almacen.dir, '.integracion.lock');
    for (;;) {
      try {
        fs.mkdirSync(candado);
        break;
      } catch {
        try {
          if (Date.now() - fs.statSync(candado).mtimeMs > 15 * 60_000) fs.rmSync(candado, { recursive: true, force: true });
        } catch {}
        await esperar(500);
      }
    }
    try {
      return await trabajo();
    } finally {
      fs.rmSync(candado, { recursive: true, force: true });
      liberar();
    }
  }

  async integrar(id, wt, spec) {
    this.actualizar(id, { paso: 'integracion' });
    const merge = gitSeguro(['merge', '--no-edit', this.principal], wt);
    if (!merge.ok) {
      const conflictos = gitSeguro(['diff', '--name-only', '--diff-filter=U'], wt).salida;
      this.volver(id, `Hay conflictos al traer los cambios de ${this.principal} a tu rama. Resuélvelos conservando ambos cambios y haz commit:\n${conflictos}`);
      return 'corregir';
    }
    if (!/Already up to date|Ya está actualizado/i.test(merge.salida)) {
      this.log(id, `Se trajeron cambios de ${this.principal}; se repiten las puertas`);
      const puertas = await this.puertas(id, wt);
      if (!puertas.ok) {
        this.volver(id, `Tras integrar ${this.principal}, fallaron las puertas:\n${puertas.detalle}`);
        return 'corregir';
      }
    }

    this.actualizar(id, { paso: 'riesgo' });
    const { archivos, lineas } = this.cambios(wt);
    let riesgo = clasificarPorReglas(archivos, lineas, this.riesgo);
    if (!riesgo) {
      const { diff, truncado } = this.diff(wt);
      const texto = await this.ejecutarPaso(id, 'clasificador-riesgo', prompts.clasificador({ id, spec, archivos, lineas, diff, truncado }), wt);
      const j = extraerJson(texto);
      riesgo = {
        nivel: j?.nivel === 'menor' ? 'menor' : 'critico',
        motivo: j?.motivo ?? 'Respuesta no válida del clasificador: se trata como crítico',
        decidido_por: 'agente',
      };
    }
    this.almacen.escribir(id, 'riesgo.json', { ...riesgo, archivos, lineas });
    this.log(id, `Riesgo ${riesgo.nivel} (${riesgo.decidido_por}): ${riesgo.motivo}`);

    if (riesgo.nivel === 'menor') return this.fusionar(id);
    this.actualizar(id, { estado: 'esperando_aprobacion', paso: null, motivo: `Riesgo crítico: ${riesgo.motivo}` });
    this.log(id, `Esperando tu aprobación. Revisa la rama ${this.almacen.leer(id).rama} y ejecuta: aprobar ${id} | rechazar ${id} "motivo"`);
    return 'espera';
  }

  async fusionar(id) {
    const t = this.almacen.leer(id);
    const actual = git(['rev-parse', '--abbrev-ref', 'HEAD'], this.raiz);
    const sucio = git(['status', '--porcelain', '--untracked-files=no'], this.raiz);
    if (actual !== this.principal || sucio) {
      this.actualizar(id, {
        estado: 'esperando_fusion',
        motivo: `Para fusionar, la carpeta principal debe estar en ${this.principal} y sin cambios sin commit. Corrígelo y vuelve a correr la fábrica.`,
      });
      this.log(id, 'No se pudo fusionar: la carpeta principal no está limpia o no está en la rama principal');
      return 'espera';
    }
    const titulo = (this.almacen.leerArchivo(id, 'spec.md').match(/^# (.+)$/m)?.[1] ?? '')
      .replace(/^Spec\s+/, '')
      .replace(/^T-\d+\s*[—:-]?\s*/, '')
      .slice(0, 100);
    const merge = gitSeguro(['merge', '--no-ff', '-m', titulo ? `${id}: ${titulo}` : id, t.rama], this.raiz);
    if (!merge.ok) {
      gitSeguro(['merge', '--abort'], this.raiz);
      this.volver(id, `${this.principal} cambió y la fusión tiene conflictos. Se repite la integración.`);
      this.actualizar(id, { estado: 'spec_lista', motivo: null });
      return 'corregir';
    }
    this.limpiarCarril(t);
    this.actualizar(id, { estado: 'fusionada', paso: null, motivo: null, fusionada: ahora() });
    this.log(id, `Fusionada en ${this.principal}`);
    return 'fusionada';
  }

  // ---------- informe ----------

  estado(id) {
    if (id) return JSON.stringify(this.almacen.leer(id), null, 2);
    const tareas = this.almacen.listar();
    if (!tareas.length) return 'No hay tareas. Crea una con: node factory/conductor/cli.mjs nueva "<pedido>"';
    const filas = tareas.map((t) =>
      [t.id, t.estado, t.paso ?? '', String(t.vueltas), `US$ ${t.costo_usd.toFixed(2)}`, t.depende_de.join(',') || '—', t.motivo ?? ''].join(' | '),
    );
    const total = tareas.reduce((s, t) => s + t.costo_usd, 0);
    return [
      'ID | estado | paso | vueltas | costo | depende de | motivo',
      ...filas,
      '',
      `Costo total: US$ ${total.toFixed(2)} · hoy: US$ ${this.almacen.costoDelDia().toFixed(2)} de ${this.cfg.presupuesto_usd_diario}`,
    ].join('\n');
  }
}
