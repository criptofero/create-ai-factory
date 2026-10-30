// Estado de las tareas en archivos: factory/tareas/T-xxx/. Es la única memoria de la fábrica.
import fs from 'node:fs';
import path from 'node:path';
import { ahora } from './util.mjs';

export const TERMINALES = ['fusionada', 'descartada'];
export const EN_CURSO = ['escribiendo_spec', 'construyendo'];

export class Almacen {
  constructor(raiz) {
    this.raiz = raiz;
    this.dir = path.join(raiz, 'factory', 'tareas');
    fs.mkdirSync(this.dir, { recursive: true });
  }

  ruta(id, archivo = '') {
    return path.join(this.dir, id, archivo);
  }

  ids() {
    return fs
      .readdirSync(this.dir)
      .filter((d) => /^T-\d+$/.test(d))
      .sort((a, b) => Number(a.slice(2)) - Number(b.slice(2)));
  }

  listar() {
    return this.ids().map((id) => this.leer(id));
  }

  existe(id) {
    return fs.existsSync(this.ruta(id, 'estado.json'));
  }

  leer(id) {
    return JSON.parse(fs.readFileSync(this.ruta(id, 'estado.json'), 'utf8'));
  }

  guardar(estado) {
    estado.actualizada = ahora();
    fs.writeFileSync(this.ruta(estado.id, 'estado.json'), `${JSON.stringify(estado, null, 2)}\n`);
    return estado;
  }

  escribir(id, archivo, contenido) {
    const destino = this.ruta(id, archivo);
    fs.mkdirSync(path.dirname(destino), { recursive: true });
    fs.writeFileSync(destino, typeof contenido === 'string' ? contenido : `${JSON.stringify(contenido, null, 2)}\n`);
  }

  leerArchivo(id, archivo) {
    const origen = this.ruta(id, archivo);
    return fs.existsSync(origen) ? fs.readFileSync(origen, 'utf8') : '';
  }

  log(id, mensaje) {
    fs.appendFileSync(this.ruta(id, 'bitacora.log'), `${ahora()} ${mensaje}\n`);
  }

  crear({ texto, origen = 'tarea', depende_de = [], huella = null }) {
    if (huella) {
      const abierta = this.listar().find((t) => t.huella === huella && !TERMINALES.includes(t.estado));
      if (abierta) {
        abierta.ocurrencias = (abierta.ocurrencias ?? 1) + 1;
        this.guardar(abierta);
        fs.appendFileSync(this.ruta(abierta.id, 'tarea.md'), `\n## Ocurrencia ${abierta.ocurrencias} (${ahora()})\n${texto}\n`);
        this.log(abierta.id, `Error repetido (huella ${huella}): ocurrencia ${abierta.ocurrencias}`);
        return { id: abierta.id, duplicada: true };
      }
    }

    const ultimo = this.ids().at(-1);
    const id = `T-${String((ultimo ? Number(ultimo.slice(2)) : 0) + 1).padStart(3, '0')}`;
    for (const dep of depende_de) {
      if (!this.existe(dep)) throw new Error(`La dependencia ${dep} no existe`);
    }
    fs.mkdirSync(this.ruta(id), { recursive: true });
    this.escribir(
      id,
      'tarea.md',
      `# ${id}\n\n- Origen: ${origen}\n- Creada: ${ahora()}\n- Depende de: ${depende_de.join(', ') || '—'}\n\n## Pedido\n${texto}\n`,
    );
    this.guardar({
      id,
      origen,
      huella,
      ocurrencias: 1,
      estado: 'en_cola',
      paso: null,
      depende_de,
      modulos: [],
      vueltas: 0,
      correcciones: null,
      rama: null,
      worktree: null,
      motivo: null,
      costo_usd: 0,
      historial: [],
      creada: ahora(),
    });
    this.log(id, `Creada (origen: ${origen})`);
    return { id, duplicada: false };
  }

  costoDelDia(fecha = ahora().slice(0, 10)) {
    let total = 0;
    for (const t of this.listar()) {
      for (const h of t.historial) if (h.inicio?.startsWith(fecha)) total += h.costo_usd ?? 0;
    }
    return total;
  }
}
