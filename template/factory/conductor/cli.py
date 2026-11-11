"""Entrada de la IA Factory. Uso: python factory/conductor/cli.py <comando> [...]"""
import asyncio
import os
import sys

sys.dont_write_bytecode = True  # no dejar __pycache__ en el proyecto

from conductor import Conductor, cargar_config  # noqa: E402
from runner import crear_runner_claude  # noqa: E402
from util import leer_texto  # noqa: E402

AYUDA = """IA Factory — comandos

  nueva "<pedido>" [--depende T-001,T-002] [--camino spec|rapido]
                                                  Crea una tarea; el triaje decide si necesita spec, salvo que fuerces el camino
  nueva --archivo error.log --origen error [--huella <id>]
                                                  Crea una tarea desde un log de error (deduplica por huella)
  plan --archivo docs/plan.md                     Descompone un plan o MVP en tareas (tú apruebas antes de crearlas)
  correr                                          Procesa la cola hasta que no quede nada que avanzar
  estado [T-001]                                  Tabla de tareas, o el detalle de una
  responder T-001 "<respuesta>"                   Responde las preguntas de una tarea en espera
  aprobar T-001                                   Fusiona una tarea crítica, o crea las tareas de un plan
  rechazar T-001 "<motivo>"                       Devuelve una tarea crítica al builder, o un plan al planificador
  reintentar T-001                                Reanuda una tarea detenida
  descartar T-001                                 Descarta una tarea y borra su rama"""


def buscar_raiz(desde):
    dir = os.path.abspath(desde)
    while True:
        if os.path.exists(os.path.join(dir, 'factory', 'config.json')):
            return dir
        padre = os.path.dirname(dir)
        if padre == dir:
            raise ValueError('No se encontró factory/config.json. Ejecuta esto dentro de un proyecto de la IA Factory.')
        dir = padre


def opciones(args):
    posicionales, flags = [], {}
    i = 0
    while i < len(args):
        if args[i].startswith('--'):
            nombre = args[i][2:]
            if i + 1 < len(args) and not args[i + 1].startswith('--'):
                flags[nombre] = args[i + 1]
                i += 1
            else:
                flags[nombre] = True
        else:
            posicionales.append(args[i])
        i += 1
    return posicionales, flags


def main(argv):
    if not argv or argv[0] in ('ayuda', '--help', '-h'):
        print(AYUDA)
        return 0
    comando, resto = argv[0], argv[1:]
    raiz = buscar_raiz(os.getcwd())
    config, riesgo = cargar_config(raiz)
    conductor = Conductor(raiz, crear_runner_claude(), config, riesgo)
    posicionales, flags = opciones(resto)
    id = posicionales[0] if posicionales else None
    texto = ' '.join(posicionales[1:])

    if comando == 'nueva':
        pedido = leer_texto(flags['archivo']) if isinstance(flags.get('archivo'), str) else ' '.join(posicionales)
        if not pedido.strip():
            raise ValueError('Falta el pedido de la tarea')
        depende = flags.get('depende')
        depende_de = [d.strip() for d in depende.split(',') if d.strip()] if isinstance(depende, str) else []
        camino = flags.get('camino') if isinstance(flags.get('camino'), str) else None
        conductor.nueva(
            pedido.strip(), origen=flags.get('origen', 'tarea'), depende_de=depende_de, huella=flags.get('huella'), camino=camino,
        )
    elif comando == 'plan':
        if not isinstance(flags.get('archivo'), str):
            raise ValueError('Indica el plan: plan --archivo docs/plan.md')
        plan = leer_texto(flags['archivo'])
        if not plan.strip():
            raise ValueError(f'El archivo {flags["archivo"]} está vacío')
        conductor.nueva(plan.strip(), origen=f'plan ({flags["archivo"]})', camino='plan')
    elif comando == 'correr':
        asyncio.run(conductor.correr())
        print(f'\n{conductor.estado()}')
    elif comando == 'estado':
        print(conductor.estado(id))
    elif comando == 'responder':
        conductor.responder(id, texto)
    elif comando == 'aprobar':
        asyncio.run(conductor.aprobar(id))
    elif comando == 'rechazar':
        conductor.rechazar(id, texto or 'sin motivo')
    elif comando == 'reintentar':
        conductor.reintentar(id)
    elif comando == 'descartar':
        conductor.descartar(id)
    else:
        print(AYUDA)
        return 1
    return 0


if __name__ == '__main__':
    # Tildes y flechas sin errores aunque la consola de Windows no use UTF-8.
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding='utf-8', errors='replace')
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError) as e:
        print(f'Error: {e}', file=sys.stderr)
        sys.exit(1)
