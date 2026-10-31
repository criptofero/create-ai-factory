"""Prueba el conductor de punta a punta con agentes simulados: git real, puertas reales, cero tokens."""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.dont_write_bytecode = True  # no dejar __pycache__ dentro de la plantilla
RAIZ_PAQUETE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ_PAQUETE / 'template' / 'factory' / 'conductor'))

from conductor import Conductor, cargar_config  # noqa: E402

os.environ.update({
    'GIT_AUTHOR_NAME': 'Prueba',
    'GIT_AUTHOR_EMAIL': 'prueba@example.com',
    'GIT_COMMITTER_NAME': 'Prueba',
    'GIT_COMMITTER_EMAIL': 'prueba@example.com',
})

# Puerta real: falla si algún archivo de src/ contiene la palabra ROMPER.
CHECK = """import os, sys
malos = [os.path.join(r, f) for r, _, fs in os.walk('src') for f in fs
         if 'ROMPER' in open(os.path.join(r, f), encoding='utf-8').read()]
if malos:
    print('ROMPER en', malos)
    sys.exit(1)
"""


def git(args, cwd):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def proyecto_nuevo():
    raiz = Path(tempfile.mkdtemp(prefix='factory-')) / 'proyecto'
    subprocess.run([sys.executable, '-m', 'create_ai_factory', str(raiz)], cwd=RAIZ_PAQUETE, check=True, capture_output=True)
    (raiz / 'check.py').write_text(CHECK, encoding='utf-8')
    git(['add', '-A'], raiz)
    git(['commit', '-m', 'puerta de prueba'], raiz)
    config, riesgo = cargar_config(str(raiz))
    config['puertas'] = [{'nombre': 'check', 'comando': f'"{sys.executable}" check.py'}]
    return {'raiz': str(raiz), 'config': config, 'riesgo': riesgo}


class RunnerFalso:
    """comportamiento[id] = {modulos, depende_de, preguntas, archivo, romper_veces, rechazar_veces, siempre_romper}"""

    def __init__(self, comportamiento=None):
        self.comportamiento = comportamiento or {}
        self.llamadas = []
        self.en_curso = 0
        self.max_simultaneas = 0
        self.contadores = {}

    async def __call__(self, agente, prompt, cwd, **_):
        id = re.search(r'T-\d{3}', prompt).group(0)
        c = self.comportamiento.get(id, {})
        self.llamadas.append({'agente': agente, 'id': id, 't': time.monotonic()})
        self.en_curso += 1
        self.max_simultaneas = max(self.max_simultaneas, self.en_curso)
        await asyncio.sleep(0.04)
        self.en_curso -= 1
        clave = f'{id}:{agente}'
        self.contadores[clave] = self.contadores.get(clave, 0) + 1
        n = self.contadores[clave]
        if agente == 'spec-writer':
            meta = {
                'modulos': c.get('modulos', [f'src/{id}.txt']),
                'depende_de': c.get('depende_de', []),
                'preguntas': c.get('preguntas', []) if n == 1 else [],
            }
            texto = f'# Spec {id} — prueba\n\n## Objetivo\nx\n\n```json\n{json.dumps(meta)}\n```'
        elif agente == 'builder':
            archivo = Path(cwd) / c.get('archivo', f'src/{id}.txt')
            archivo.parent.mkdir(parents=True, exist_ok=True)
            romper = c.get('siempre_romper') or n <= c.get('romper_veces', 0)
            archivo.write_text('ROMPER\n' if romper else f'hecho {id} intento {n}\n', encoding='utf-8')
            texto = 'Listo.\n```json\n{"estado": "listo", "motivo": ""}\n```'
        elif agente.startswith('revisor-'):
            rechaza = agente == 'revisor-codigo' and n <= c.get('rechazar_veces', 0)
            v = {'aprobado': False, 'hallazgos': [{'gravedad': 'media', 'archivo': 'src', 'detalle': 'falta algo'}]} if rechaza else {'aprobado': True, 'hallazgos': []}
            texto = json.dumps(v)
        elif agente == 'approver':
            texto = json.dumps({'decision': 'corregir', 'instrucciones': ['1. agrega lo que falta']})
        else:
            texto = json.dumps({'nivel': 'menor', 'motivo': 'archivo aislado'})
        return {'ok': True, 'texto': texto, 'costo_usd': 0.01, 'tokens': {'entrada': 10, 'salida': 5}}

    def de(self, agente):
        return [l for l in self.llamadas if l['agente'] == agente]

    def inicio(self, id, agente):
        return next(l['t'] for l in self.llamadas if l['id'] == id and l['agente'] == agente)

    def fin(self, id, agente):
        return [l['t'] for l in self.llamadas if l['id'] == id and l['agente'] == agente][-1]


def crear_conductor(p, falso):
    return Conductor(p['raiz'], falso, p['config'], p['riesgo'], salida=lambda *_: None)


class PruebasConductor(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        # git corre de forma síncrona a propósito; el modo debug de asyncio lo reporta como lento.
        asyncio.get_running_loop().set_debug(False)

    async def test_una_tarea_recorre_todo_el_pipeline_y_se_fusiona(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('crear archivo')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada', t['motivo'])
        self.assertTrue((Path(p['raiz']) / 'src' / 'T-001.txt').exists(), 'el cambio está en main')
        self.assertFalse(os.path.exists(c.carril('T-001')), 'el worktree se eliminó')
        self.assertEqual(
            [l['agente'] for l in f.llamadas],
            ['spec-writer', 'builder', 'revisor-seguridad', 'revisor-codigo', 'clasificador-riesgo'],
        )
        self.assertFalse(f.de('revisor-ux'), 'sin cambios de frontend no se lanza revisor UX')
        self.assertFalse(f.de('approver'), 'si todos aprueban no se gasta en el approver')
        self.assertTrue(t['costo_usd'] > 0 and any(h['paso'] == 'puerta:check' and h['ok'] for h in t['historial']))
        self.assertEqual(git(['log', '-1', '--format=%s'], p['raiz']), 'T-001: prueba')

    async def test_respeta_dependencias_y_corre_en_paralelo_lo_independiente(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('base')
        c.nueva('depende de la base', depende_de=['T-001'])
        c.nueva('independiente')
        await c.correr()

        for id in ('T-001', 'T-002', 'T-003'):
            self.assertEqual(c.almacen.leer(id)['estado'], 'fusionada')
        self.assertGreater(f.inicio('T-002', 'spec-writer'), f.fin('T-001', 'clasificador-riesgo'), 'T-002 empezó después de fusionarse T-001')
        self.assertGreater(f.max_simultaneas, 1, 'T-001 y T-003 corrieron a la vez')

    async def test_dos_tareas_que_tocan_los_mismos_modulos_no_construyen_a_la_vez(self):
        p = proyecto_nuevo()
        f = RunnerFalso({
            'T-001': {'modulos': ['src/compartido'], 'archivo': 'src/compartido/a.txt'},
            'T-002': {'modulos': ['src/compartido'], 'archivo': 'src/compartido/b.txt'},
        })
        c = crear_conductor(p, f)
        c.nueva('a')
        c.nueva('b')
        await c.correr()

        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertEqual(c.almacen.leer('T-002')['estado'], 'fusionada')
        primera, segunda = sorted(['T-001', 'T-002'], key=lambda id: f.inicio(id, 'builder'))
        self.assertGreater(f.inicio(segunda, 'builder'), f.fin(primera, 'clasificador-riesgo'))

    async def test_si_fallan_las_puertas_vuelve_al_builder_con_el_error(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'romper_veces': 1}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada')
        self.assertEqual(t['vueltas'], 1)
        self.assertEqual(len(f.de('builder')), 2)

    async def test_un_rechazo_del_revisor_pasa_por_el_approver_y_vuelve_al_builder(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'rechazar_veces': 1}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertEqual(len(f.de('approver')), 1)
        self.assertEqual(len(f.de('builder')), 2)

    async def test_se_detiene_al_superar_el_maximo_de_vueltas(self):
        p = proyecto_nuevo()
        p['config']['max_vueltas'] = 2
        f = RunnerFalso({'T-001': {'siempre_romper': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('vueltas', t['motivo'])
        self.assertEqual(len(f.de('builder')), 3)

    async def test_un_cambio_en_ruta_critica_espera_aprobacion_humana(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'archivo': 'src/auth/login.txt', 'modulos': ['src/auth']}})
        c = crear_conductor(p, f)
        c.nueva('login')
        await c.correr()

        login = Path(p['raiz']) / 'src' / 'auth' / 'login.txt'
        self.assertEqual(c.almacen.leer('T-001')['estado'], 'esperando_aprobacion')
        self.assertFalse(login.exists(), 'no llegó a main sin aprobación')
        self.assertFalse(f.de('clasificador-riesgo'), 'las reglas decidieron sin gastar tokens')

        await c.aprobar('T-001')
        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertTrue(login.exists())

    async def test_las_preguntas_de_la_spec_detienen_la_tarea_hasta_que_el_humano_responde(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'preguntas': ['¿Incluye el día final?']}})
        c = crear_conductor(p, f)
        c.nueva('filtro por fecha')
        await c.correr()
        self.assertEqual(c.almacen.leer('T-001')['estado'], 'esperando_humano')
        self.assertFalse(f.de('builder'))

        c.responder('T-001', 'Sí, incluye el día final')
        await c.correr()
        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertIn('incluye el día final', c.almacen.leer_archivo('T-001', 'tarea.md'))

    def test_un_error_repetido_con_la_misma_huella_no_crea_tareas_nuevas(self):
        p = proyecto_nuevo()
        c = crear_conductor(p, RunnerFalso())
        a = c.nueva('TypeError en /pago', origen='error', huella='abc123')
        b = c.nueva('TypeError en /pago otra vez', origen='error', huella='abc123')
        self.assertEqual(a['id'], b['id'])
        self.assertTrue(b['duplicada'])
        self.assertEqual(c.almacen.leer(a['id'])['ocurrencias'], 2)
        self.assertEqual(len(c.almacen.ids()), 1)


if __name__ == '__main__':
    unittest.main()
