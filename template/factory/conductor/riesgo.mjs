// Reglas deterministas de riesgo. Devuelven null cuando no alcanzan a decidir y entonces decide el agente.
import { coincide } from './util.mjs';

export function clasificarPorReglas(archivos, lineas, reglas) {
  const criticos = archivos.filter((a) => coincide(a, reglas.critico));
  if (criticos.length) {
    return { nivel: 'critico', motivo: `Toca rutas críticas: ${criticos.join(', ')}`, decidido_por: 'reglas' };
  }
  if (lineas > reglas.max_lineas_menor) {
    return { nivel: 'critico', motivo: `${lineas} líneas cambiadas (máximo para menor: ${reglas.max_lineas_menor})`, decidido_por: 'reglas' };
  }
  if (archivos.length && archivos.every((a) => coincide(a, reglas.menor))) {
    return { nivel: 'menor', motivo: 'Solo toca rutas de cambio menor', decidido_por: 'reglas' };
  }
  return null;
}
