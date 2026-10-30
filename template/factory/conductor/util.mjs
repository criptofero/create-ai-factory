// Utilidades sin dependencias externas: globs, JSON en texto de agentes y comandos de shell.
import { spawn, execFileSync } from 'node:child_process';

export function globARegex(patron) {
  let re = '';
  for (let i = 0; i < patron.length; i++) {
    const c = patron[i];
    if (c === '*') {
      if (patron[i + 1] === '*') {
        i++;
        if (patron[i + 1] === '/') {
          i++;
          re += '(?:.*/)?';
        } else {
          re += '.*';
        }
      } else {
        re += '[^/]*';
      }
    } else if (c === '?') {
      re += '[^/]';
    } else {
      re += c.replace(/[.+^${}()|[\]\\]/g, '\\$&');
    }
  }
  return new RegExp(`^${re}$`);
}

export function coincide(ruta, patrones = []) {
  const normal = ruta.replaceAll('\\', '/');
  return patrones.some((p) => globARegex(p).test(normal));
}

// Dos listas de módulos (rutas o globs) se pisan si alguna ruta de una coincide con la otra
// o si comparten prefijo de carpeta.
export function modulosSeCruzan(a = [], b = []) {
  const base = (p) => p.replaceAll('\\', '/').split('*')[0].replace(/\/$/, '');
  return a.some((x) =>
    b.some((y) => {
      const bx = base(x);
      const by = base(y);
      if (!bx || !by) return true;
      return bx === by || bx.startsWith(`${by}/`) || by.startsWith(`${bx}/`) || coincide(x, [y]) || coincide(y, [x]);
    }),
  );
}

// Los agentes terminan su respuesta con un bloque JSON. Se toma el último bloque ```json;
// si no hay, el último objeto {...} que se pueda parsear.
export function extraerJson(texto = '') {
  const bloques = [...texto.matchAll(/```json\s*([\s\S]*?)```/g)];
  for (let i = bloques.length - 1; i >= 0; i--) {
    try {
      return JSON.parse(bloques[i][1]);
    } catch {}
  }
  const fin = texto.lastIndexOf('}');
  for (let ini = texto.lastIndexOf('{', fin); ini >= 0; ini = texto.lastIndexOf('{', ini - 1)) {
    try {
      return JSON.parse(texto.slice(ini, fin + 1));
    } catch {}
  }
  return null;
}

export function quitarBloqueMeta(texto = '') {
  return texto.replace(/```json\s*[\s\S]*?```\s*$/, '').trim();
}

export function git(args, cwd) {
  return execFileSync('git', args, { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim();
}

export function gitSeguro(args, cwd) {
  try {
    return { ok: true, salida: git(args, cwd) };
  } catch (e) {
    return { ok: false, salida: `${e.stdout ?? ''}${e.stderr ?? ''}`.trim() };
  }
}

export function ejecutarShell(comando, cwd, timeoutMs) {
  return new Promise((resolve) => {
    const hijo = spawn(comando, { cwd, shell: true });
    let salida = '';
    const guardar = (d) => {
      salida = (salida + d).slice(-20000);
    };
    hijo.stdout.on('data', guardar);
    hijo.stderr.on('data', guardar);
    const reloj = timeoutMs ? setTimeout(() => hijo.kill(), timeoutMs) : null;
    hijo.on('close', (codigo) => {
      if (reloj) clearTimeout(reloj);
      resolve({ ok: codigo === 0, codigo, salida });
    });
  });
}

export function cola(texto, max = 4000) {
  return texto.length > max ? `…(recortado)\n${texto.slice(-max)}` : texto;
}

export function ahora() {
  return new Date().toISOString();
}
