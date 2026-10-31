"""Ejecuta un agente con `claude -p` en una sesión nueva, sin historial: cada paso arranca limpio."""
import asyncio
import json
import os
import shutil


def crear_runner_claude(comando=None):
    comando = comando or os.environ.get('FACTORY_CLAUDE_CMD') or 'claude'

    async def ejecutar_agente(agente, prompt, cwd, modelo=None, herramientas=(), prohibidas=(), presupuesto_usd=None, timeout_s=None):
        args = ['-p', '--agent', agente, '--output-format', 'json', '--permission-mode', 'acceptEdits']
        if modelo:
            args += ['--model', modelo]
        if presupuesto_usd:
            args += ['--max-budget-usd', f'{presupuesto_usd:.2f}']
        if herramientas:
            args += ['--allowedTools', *herramientas]
        if prohibidas:
            args += ['--disallowedTools', *prohibidas]

        ejecutable = shutil.which(comando) or comando
        try:
            # El prompt va por stdin: evita el límite de longitud y los problemas de comillas en Windows.
            hijo = await asyncio.create_subprocess_exec(
                ejecutable, *args, cwd=cwd,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
        except OSError as e:
            return {'ok': False, 'texto': f'No se pudo ejecutar {comando}: {e}', 'costo_usd': 0, 'tokens': None}
        try:
            stdout, stderr = await asyncio.wait_for(hijo.communicate(prompt.encode('utf-8')), timeout_s)
        except asyncio.TimeoutError:
            hijo.kill()
            await hijo.wait()
            return {'ok': False, 'texto': f'Se superó el tiempo máximo del paso ({timeout_s} s)', 'costo_usd': 0, 'tokens': None}

        salida = stdout.decode('utf-8', 'replace')
        try:
            r = json.loads(salida)
        except ValueError:
            r = None
        if not isinstance(r, dict):
            error = stderr.decode('utf-8', 'replace') or salida
            return {'ok': False, 'texto': f'Salida no válida (código {hijo.returncode}): {error[-2000:]}', 'costo_usd': 0, 'tokens': None}
        u = r.get('usage') or {}
        return {
            'ok': not r.get('is_error') and hijo.returncode == 0,
            'texto': r.get('result') or '',
            'costo_usd': r.get('total_cost_usd') or 0,
            'tokens': {
                'entrada': u.get('input_tokens', 0),
                'salida': u.get('output_tokens', 0),
                'cache_lectura': u.get('cache_read_input_tokens', 0),
                'cache_escritura': u.get('cache_creation_input_tokens', 0),
            },
        }

    return ejecutar_agente
