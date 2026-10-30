// Paquete de contexto de cada paso. Cada agente recibe solo lo que necesita: así se ahorran tokens.

export function spec({ id, tarea, abiertas }) {
  const lista = abiertas.length
    ? abiertas.map((a) => `- ${a.id} [${a.estado}] ${a.pedido}${a.modulos.length ? ` · módulos: ${a.modulos.join(', ')}` : ''}`).join('\n')
    : '- ninguna';
  return `Tarea ${id}.

${tarea}

## Tareas abiertas en la fábrica
Úsalas para detectar dependencias y para no declarar módulos que otra tarea ya está tocando.
${lista}

Escribe la spec con tu formato de entrega. Usa ${id} como identificador.`;
}

export function builder({ id, spec, rama, correcciones }) {
  const pendientes = correcciones ? `## Correcciones pendientes (atiéndelas antes que nada)\n${correcciones}\n\n` : '';
  return `Tarea ${id}. Ya estás en la rama ${rama}, en tu propio worktree.

${pendientes}## Spec
${spec}`;
}

export function revisor({ id, spec, diff, truncado, principal }) {
  const nota = truncado ? ` (recortado: usa \`git diff ${principal}...HEAD\` para ver el resto)` : '';
  return `Revisa el cambio de la tarea ${id}.

## Spec
${spec}

## Diff contra ${principal}${nota}
\`\`\`diff
${diff}
\`\`\``;
}

export function approver({ id, spec, veredictos }) {
  return `Tarea ${id}. Al menos un revisor rechazó el cambio.

## Spec
${spec}

## Veredictos
\`\`\`json
${JSON.stringify(veredictos, null, 2)}
\`\`\``;
}

export function clasificador({ id, spec, archivos, lineas, diff, truncado }) {
  return `Clasifica el riesgo de fusionar la tarea ${id}.

## Spec
${spec}

## Archivos cambiados (${lineas} líneas)
${archivos.map((a) => `- ${a}`).join('\n')}

## Diff${truncado ? ' (recortado)' : ''}
\`\`\`diff
${diff}
\`\`\``;
}
