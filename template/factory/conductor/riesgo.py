"""Reglas deterministas de riesgo. Devuelven None cuando no alcanzan a decidir y entonces decide el agente."""
from util import coincide


def clasificar_por_reglas(archivos, lineas, reglas):
    criticos = [a for a in archivos if coincide(a, reglas['critico'])]
    if criticos:
        return {'nivel': 'critico', 'motivo': f'Toca rutas críticas: {", ".join(criticos)}', 'decidido_por': 'reglas'}
    if lineas > reglas['max_lineas_menor']:
        return {
            'nivel': 'critico',
            'motivo': f'{lineas} líneas cambiadas (máximo para menor: {reglas["max_lineas_menor"]})',
            'decidido_por': 'reglas',
        }
    if archivos and all(coincide(a, reglas['menor']) for a in archivos):
        return {'nivel': 'menor', 'motivo': 'Solo toca rutas de cambio menor', 'decidido_por': 'reglas'}
    return None
