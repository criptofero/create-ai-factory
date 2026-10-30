// Ejecuta un agente con `claude -p` en una sesión nueva, sin historial: cada paso arranca limpio.
import { spawn } from 'node:child_process';

export function crearRunnerClaude({ comando = process.env.FACTORY_CLAUDE_CMD || 'claude' } = {}) {
  return function ejecutarAgente({ agente, modelo, prompt, cwd, herramientas = [], prohibidas = [], presupuestoUsd, timeoutMs }) {
    const args = ['-p', '--agent', agente, '--output-format', 'json', '--permission-mode', 'acceptEdits'];
    if (modelo) args.push('--model', modelo);
    if (presupuestoUsd) args.push('--max-budget-usd', presupuestoUsd.toFixed(2));
    if (herramientas.length) args.push('--allowedTools', ...herramientas);
    if (prohibidas.length) args.push('--disallowedTools', ...prohibidas);

    return new Promise((resolve) => {
      // El prompt va por stdin: evita el límite de longitud y los problemas de comillas en Windows.
      const hijo = spawn(comando, args, { cwd, stdio: ['pipe', 'pipe', 'pipe'] });
      let stdout = '';
      let stderr = '';
      hijo.stdout.on('data', (d) => (stdout += d));
      hijo.stderr.on('data', (d) => (stderr += d));
      const reloj = timeoutMs ? setTimeout(() => hijo.kill(), timeoutMs) : null;
      hijo.on('error', (e) => resolve({ ok: false, texto: `No se pudo ejecutar ${comando}: ${e.message}`, costoUsd: 0, tokens: null }));
      hijo.on('close', (codigo) => {
        if (reloj) clearTimeout(reloj);
        let r = null;
        try {
          r = JSON.parse(stdout);
        } catch {}
        if (!r) {
          resolve({ ok: false, texto: `Salida no válida (código ${codigo}): ${(stderr || stdout).slice(-2000)}`, costoUsd: 0, tokens: null });
          return;
        }
        const u = r.usage ?? {};
        resolve({
          ok: !r.is_error && codigo === 0,
          texto: r.result ?? '',
          costoUsd: r.total_cost_usd ?? 0,
          tokens: {
            entrada: u.input_tokens ?? 0,
            salida: u.output_tokens ?? 0,
            cache_lectura: u.cache_read_input_tokens ?? 0,
            cache_escritura: u.cache_creation_input_tokens ?? 0,
          },
        });
      });
      hijo.stdin.end(prompt);
    });
  };
}
