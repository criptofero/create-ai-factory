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
from puerta_plan import verificar_plan  # noqa: E402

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

# Puerta real de tests: cada tests/*_test.txt dice qué archivo espera; falla si ese archivo no existe.
CHECK_TESTS = """import os, sys
faltan = []
for f in (os.listdir('tests') if os.path.isdir('tests') else []):
    for linea in open(os.path.join('tests', f), encoding='utf-8'):
        if linea.startswith('espera: ') and not os.path.exists(linea[8:].strip()):
            faltan.append(linea[8:].strip())
if faltan:
    print('falta', faltan)
    sys.exit(1)
"""


def git(args, cwd):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def proyecto_nuevo():
    raiz = Path(tempfile.mkdtemp(prefix='factory-')) / 'proyecto'
    subprocess.run([sys.executable, '-m', 'create_ai_factory', str(raiz)], cwd=RAIZ_PAQUETE, check=True, capture_output=True)
    (raiz / 'check.py').write_text(CHECK, encoding='utf-8')
    (raiz / 'check_tests.py').write_text(CHECK_TESTS, encoding='utf-8')
    git(['add', '-A'], raiz)
    git(['commit', '-m', 'puertas de prueba'], raiz)
    config, riesgo = cargar_config(str(raiz))
    config['puertas'] = [
        {'nombre': 'check', 'comando': f'"{sys.executable}" check.py'},
        {'nombre': 'tests', 'comando': f'"{sys.executable}" check_tests.py'},
    ]
    return {'raiz': str(raiz), 'config': config, 'riesgo': riesgo}


def spec_valida(id, modulo, es_error=False):
    error = ''
    if es_error:
        error = ('## Comportamiento actual\nFalla.\n\n## Comportamiento esperado\nNo falla.\n\n'
                 '## Comportamiento que no cambia\nTodo lo demás.\n\n')
    return f"""# Spec {id} — prueba

## Objetivo
Crear {modulo}.

## Contexto relevante
- El pedido solo pide el archivo. [pedido]

## Historias de usuario
- HU-1 (P1): Como dueño, quiero el archivo, para probar la fábrica. [pedido]

{error}## Requisitos
- RF-001: El sistema DEBE crear {modulo}. [pedido]

## Escenarios de aceptación
- EA-001 (RF-001): Dado un repo vacío, cuando corre la tarea, entonces existe {modulo}. Test: tests/{id}_test.txt.

## Casos borde y errores
- Ninguno.

## Fuera de alcance
- Todo lo demás.

## Supuestos
- Ninguno.

## Plan para el builder
1. Test de que existe el archivo."""


PLAN = """# MVP de prueba

## Base del sistema
Esqueleto del proyecto y modelo de datos de conversaciones.

## Inbox de mensajes
Ver y responder los mensajes que llegan, sobre la base del sistema.

## Textos de la interfaz
Corregir los textos de bienvenida.
"""

PLAN_ENTREGA = {'tareas': [
    {'clave': 'P1', 'titulo': 'Base', 'pedido': 'Crear el esqueleto y el modelo de conversaciones.', 'camino': 'spec',
     'depende_de': [], 'modulos': ['src/base'], 'fuente': 'Base del sistema'},
    {'clave': 'P2', 'titulo': 'Inbox', 'pedido': 'Mostrar y responder los mensajes que llegan al inbox.', 'camino': 'spec',
     'depende_de': ['P1'], 'modulos': ['src/inbox'], 'fuente': 'Inbox de mensajes'},
    {'clave': 'P3', 'titulo': 'Textos', 'pedido': 'Corregir los textos de bienvenida de la interfaz.', 'camino': 'rapido',
     'depende_de': [], 'modulos': ['src/textos'], 'fuente': 'Textos de la interfaz'},
], 'preguntas': []}

PLAN_INVENTADO = {'tareas': [{**PLAN_ENTREGA['tareas'][0], 'fuente': 'Ventas por WhatsApp'}], 'preguntas': []}


class RunnerFalso:
    """comportamiento[id] = {modulos, depende_de, preguntas, archivo, romper_veces, rechazar_veces, siempre_romper,
    spec_mala_veces, codigo_primero, test_que_pasa}"""

    def __init__(self, comportamiento=None):
        self.comportamiento = comportamiento or {}
        self.llamadas = []
        self.prompts = {}
        self.en_curso = 0
        self.max_simultaneas = 0
        self.contadores = {}

    async def __call__(self, agente, prompt, cwd, **_):
        id = re.search(r'T-\d{3}', prompt.split('# Tu tarea ahora')[-1]).group(0)
        c = self.comportamiento.get(id, {})
        self.llamadas.append({'agente': agente, 'id': id, 't': time.monotonic()})
        self.prompts.setdefault(agente, prompt)
        self.en_curso += 1
        self.max_simultaneas = max(self.max_simultaneas, self.en_curso)
        await asyncio.sleep(0.04)
        self.en_curso -= 1
        clave = f'{id}:{agente}'
        self.contadores[clave] = self.contadores.get(clave, 0) + 1
        n = self.contadores[clave]
        archivo_rel = c.get('archivo', f'src/{id}.txt')
        if agente == 'triaje':
            texto = json.dumps({
                'camino': c.get('camino', 'spec'), 'motivo': 'prueba', 'modulos': c.get('modulos', [archivo_rel]),
                'ficha': {'objetivo': f'Crear {archivo_rel}', 'criterios': [f'Existe {archivo_rel}']},
            })
        elif agente == 'planificador':
            entrega = c['plan_malo'] if n <= c.get('plan_malo_veces', 0) else c['plan']
            texto = f'Propuesta:\n```json\n{json.dumps(entrega)}\n```'
        elif agente == 'spec-writer':
            meta = {
                'modulos': c.get('modulos', [archivo_rel]),
                'depende_de': c.get('depende_de', []),
                'preguntas': c.get('preguntas', []) if n == 1 or c.get('preguntas_siempre') else [],
            }
            es_error = 'Origen: error' in prompt
            spec = '# Spec mala\n\n## Objetivo\nx' if n <= c.get('spec_mala_veces', 0) else spec_valida(id, archivo_rel, es_error)
            texto = f'{spec}\n\n```json\n{json.dumps(meta)}\n```'
        elif agente == 'builder' and c.get('necesita_spec') and n == 1:
            texto = '```json\n{"estado": "necesita_spec", "motivo": "cambia un contrato"}\n```'
        elif agente == 'builder':
            if c.get('romper_distinto'):
                # Cada intento falla con un error distinto: hay progreso aparente, así que manda el máximo de vueltas.
                otro = Path(cwd) / 'src' / f'{id}-{"abcdefgh"[n]}.txt'
                otro.parent.mkdir(parents=True, exist_ok=True)
                otro.write_text('ROMPER\n', encoding='utf-8')
            archivo = Path(cwd) / archivo_rel
            test = Path(cwd) / 'tests' / f'{id}_test.txt'
            archivo.parent.mkdir(parents=True, exist_ok=True)
            test.parent.mkdir(parents=True, exist_ok=True)
            romper = c.get('siempre_romper') or n <= c.get('romper_veces', 0)
            if c.get('codigo_primero') and n == 1:
                archivo.write_text('código sin test\n', encoding='utf-8')
                git(['add', '-A'], cwd)
                git(['commit', '-m', f'{id}: código primero'], cwd)
            if not test.exists():
                espera = 'check.py' if c.get('test_que_pasa') and n == 1 else archivo_rel
                test.write_text(f'espera: {espera}\n', encoding='utf-8')
                git(['add', '-A'], cwd)
                git(['commit', '-m', f'{id}: rojo - existe el archivo'], cwd)
            archivo.write_text('ROMPER\n' if romper else f'hecho {id} intento {n}\n', encoding='utf-8')
            texto = 'Listo.\n```json\n{"estado": "listo", "motivo": ""}\n```'
        elif agente.startswith('revisor-'):
            rechaza = agente == 'revisor-codigo' and n <= c.get('rechazar_veces', 0)
            v = {'aprobado': False, 'hallazgos': [{'gravedad': 'media', 'archivo': 'src', 'detalle': 'falta algo'}]} if rechaza else {'aprobado': True, 'hallazgos': []}
            if 'revisión de verificación' in prompt and c.get('nuevo_en_verificacion'):
                v = {'aprobado': False, 'hallazgos': [{'gravedad': 'media', 'archivo': 'src/otro', 'detalle': 'algo nuevo', 'previo': False}]}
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
            ['triaje', 'spec-writer', 'builder', 'revisor-seguridad', 'revisor-codigo', 'clasificador-riesgo'],
        )
        self.assertFalse(f.de('revisor-ux'), 'sin cambios de frontend no se lanza revisor UX')
        self.assertFalse(f.de('approver'), 'si todos aprueban no se gasta en el approver')
        self.assertTrue(t['costo_usd'] > 0 and any(h['paso'] == 'puerta:check' and h['ok'] for h in t['historial']))
        self.assertIn('T-001: prueba', git(['log', '--format=%s'], p['raiz']).splitlines())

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
        p['config']['limites']['spec']['max_vueltas'] = 2
        f = RunnerFalso({'T-001': {'romper_distinto': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('vueltas', t['motivo'])
        self.assertEqual(len(f.de('builder')), 3)
        self.assertIn('reintentar T-001', c.almacen.leer_archivo('T-001', 'diagnostico.md'))

    async def test_si_el_mismo_fallo_se_repite_se_detiene_sin_gastar_mas_vueltas(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'siempre_romper': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('Sin progreso', t['motivo'])
        self.assertEqual(len(f.de('builder')), 2, 'paró al repetirse el fallo, sin llegar al máximo de 3 vueltas')
        self.assertIn('Sin progreso', c.almacen.leer_archivo('T-001', 'diagnostico.md'))

    async def test_el_builder_recibe_las_puertas_para_correrlas_antes_de_entregar(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        self.assertIn('## Antes de entregar', f.prompts['builder'])
        self.assertIn('check_tests.py', f.prompts['builder'])

    async def test_en_la_segunda_vuelta_solo_verifica_el_revisor_que_rechazo(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'rechazar_veces': 1, 'nuevo_en_verificacion': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada', c.almacen.leer('T-001')['motivo'])
        self.assertEqual(len(f.de('revisor-seguridad')), 1, 'quien aprobó no vuelve a revisar')
        self.assertEqual(len(f.de('revisor-codigo')), 2)
        self.assertIn('algo nuevo', c.almacen.leer_archivo('T-001', 'notas.md'), 'lo nuevo no grave queda como nota y no bloquea')

    async def test_se_detiene_al_superar_los_minutos_de_trabajo(self):
        p = proyecto_nuevo()
        p['config']['limites']['spec']['max_minutos'] = 0.0001
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('minutos', t['motivo'])
        self.assertFalse(f.de('builder'))

    async def test_tras_dos_rondas_de_preguntas_la_tarea_se_detiene(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'preguntas': ['¿Cuál?'], 'preguntas_siempre': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        for respuesta in ('esta', 'la otra'):
            await c.correr()
            self.assertEqual(c.almacen.leer('T-001')['estado'], 'esperando_humano')
            c.responder('T-001', respuesta)
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('rondas', t['motivo'])

    async def test_el_triaje_manda_una_correccion_pequena_por_el_camino_rapido(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'camino': 'rapido'}})
        c = crear_conductor(p, f)
        c.nueva('corregir un texto')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada', t['motivo'])
        self.assertEqual(t['camino'], 'rapido')
        self.assertFalse(f.de('spec-writer'), 'el camino rápido no escribe spec')
        self.assertIn('## Ficha', f.prompts['builder'])
        self.assertIn('Existe src/T-001.txt', f.prompts['builder'])
        self.assertFalse((Path(p['raiz']) / 'brain' / 'specs' / 'T-001.md').exists(), 'una ficha no es un contrato del brain')

    async def test_si_el_builder_pide_spec_la_tarea_pasa_al_camino_spec(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'camino': 'rapido', 'necesita_spec': True}})
        c = crear_conductor(p, f)
        c.nueva('parece pequeño')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada', t['motivo'])
        self.assertEqual(t['camino'], 'spec')
        self.assertEqual(len(f.de('spec-writer')), 1)
        self.assertEqual(len(f.de('builder')), 2)

    async def test_forzar_el_camino_se_salta_el_triaje(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('x', camino='rapido')
        await c.correr()

        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertFalse(f.de('triaje'))
        self.assertFalse(f.de('spec-writer'))

    async def test_un_plan_aprobado_se_convierte_en_tareas_con_sus_dependencias(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'plan': PLAN_ENTREGA, 'plan_malo': PLAN_INVENTADO, 'plan_malo_veces': 1}})
        c = crear_conductor(p, f)
        c.nueva(PLAN, origen='plan', camino='plan')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'esperando_aprobacion', t['motivo'])
        self.assertEqual(len(f.de('planificador')), 2, 'la primera propuesta citaba una sección inventada')
        self.assertIn('Ventas por WhatsApp', c.almacen.leer_archivo('T-001', 'puerta-plan-v1.md'))
        self.assertIn('| P2 |', c.almacen.leer_archivo('T-001', 'plan-propuesto.md'))
        self.assertEqual(c.almacen.ids(), ['T-001'], 'nada se crea antes de tu aprobación')

        await c.aprobar('T-001')
        self.assertEqual(c.almacen.leer('T-001')['estado'], 'planificada')
        base, inbox, texto = (c.almacen.leer(i) for i in ('T-002', 'T-003', 'T-004'))
        self.assertEqual(base['depende_de'], [])
        self.assertEqual(inbox['depende_de'], ['T-002'])
        self.assertEqual(texto['camino'], 'rapido')

        await c.correr()
        for id in ('T-002', 'T-003', 'T-004'):
            self.assertEqual(c.almacen.leer(id)['estado'], 'fusionada', c.almacen.leer(id)['motivo'])
        self.assertFalse(f.de('triaje'), 'las tareas del plan ya traen su camino')
        self.assertGreater(f.inicio('T-003', 'spec-writer'), f.fin('T-002', 'clasificador-riesgo'))

    async def test_las_tareas_de_un_plan_esperan_si_el_proyecto_no_tiene_stack(self):
        p = proyecto_nuevo()
        p['config']['puertas'] = []
        f = RunnerFalso({'T-001': {'plan': PLAN_ENTREGA}})
        c = crear_conductor(p, f)
        c.nueva(PLAN, origen='plan', camino='plan')
        await c.correr()
        await c.aprobar('T-001')
        await c.correr()

        self.assertIn('/iniciar-proyecto', c.almacen.leer('T-002')['motivo'])
        self.assertFalse(f.de('spec-writer'))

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

    async def test_cada_agente_recibe_su_skill_y_su_proceso_en_el_prompt(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        self.assertIn('skill `spec-driven-development`', f.prompts['spec-writer'])
        self.assertIn('brain/procesos/spec-writer.md', f.prompts['spec-writer'])
        self.assertIn('skill `tdd`', f.prompts['builder'])
        self.assertIn('brain/convenciones/codigo.md', f.prompts['builder'])
        self.assertIn('Comentarios en español', f.prompts['builder'])
        self.assertIn('skill `revision-de-codigo`', f.prompts['revisor-codigo'])
        self.assertIn('Comentarios en español', f.prompts['revisor-codigo'])
        self.assertIn('skill `revision-de-seguridad`', f.prompts['revisor-seguridad'])
        self.assertNotIn('skill `depuracion-sistematica`', f.prompts['builder'], 'la skill de errores solo va en tareas de error')

    async def test_una_tarea_de_error_recibe_tambien_la_skill_de_depuracion(self):
        p = proyecto_nuevo()
        f = RunnerFalso()
        c = crear_conductor(p, f)
        c.nueva('TypeError en /pago', origen='error', huella='h1')
        await c.correr()
        self.assertIn('skill `depuracion-sistematica`', f.prompts['spec-writer'])
        self.assertIn('skill `depuracion-sistematica`', f.prompts['builder'])

    async def test_una_spec_que_no_cumple_la_plantilla_vuelve_al_spec_writer(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'spec_mala_veces': 1}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        self.assertEqual(c.almacen.leer('T-001')['estado'], 'fusionada')
        self.assertEqual(len(f.de('spec-writer')), 2)
        self.assertIn('Falta la sección', c.almacen.leer_archivo('T-001', 'puerta-spec-v1.md'))

    async def test_si_la_spec_nunca_pasa_la_puerta_la_tarea_se_detiene(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'spec_mala_veces': 99}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'detenida')
        self.assertIn('puerta de spec', t['motivo'])
        self.assertFalse(f.de('builder'), 'una spec que no pasa no llega al builder')

    async def test_codigo_antes_del_test_se_descarta_y_el_builder_empieza_de_nuevo(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'codigo_primero': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada')
        self.assertEqual(len(f.de('builder')), 2)
        self.assertEqual([h['ok'] for h in t['historial'] if h['paso'] == 'puerta:tdd'], [False, True])
        self.assertNotIn('T-001: código primero', git(['log', '--format=%s'], p['raiz']), 'el commit sin TDD no llegó a main')

    async def test_un_test_que_ya_pasaba_en_el_commit_rojo_no_cuenta_como_tdd(self):
        p = proyecto_nuevo()
        f = RunnerFalso({'T-001': {'test_que_pasa': True}})
        c = crear_conductor(p, f)
        c.nueva('x')
        await c.correr()

        t = c.almacen.leer('T-001')
        self.assertEqual(t['estado'], 'fusionada')
        self.assertEqual(len(f.de('builder')), 2)
        self.assertIn('ya pasaban', c.almacen.leer_archivo('T-001', 'bitacora.log'))

    async def test_al_fusionar_la_spec_queda_registrada_como_contrato_en_el_brain(self):
        p = proyecto_nuevo()
        c = crear_conductor(p, RunnerFalso())
        c.nueva('x')
        await c.correr()

        specs = Path(p['raiz']) / 'brain' / 'specs'
        self.assertIn('RF-001', (specs / 'T-001.md').read_text(encoding='utf-8'))
        self.assertIn('[T-001 — prueba](T-001.md)', (specs / 'INDICE.md').read_text(encoding='utf-8'))
        self.assertEqual(git(['status', '--porcelain', '--untracked-files=no'], p['raiz']), '', 'main quedó limpio')


class PruebasPuertaSpec(unittest.TestCase):
    def setUp(self):
        from puerta_spec import verificar_spec
        self.verificar = verificar_spec
        self.raiz = proyecto_nuevo()['raiz']

    def test_una_spec_completa_pasa(self):
        self.assertEqual(self.verificar(spec_valida('T-001', 'src/a.txt'), self.raiz), [])

    def test_una_linea_sin_fuente_no_pasa(self):
        spec = spec_valida('T-001', 'src/a.txt').replace('crear src/a.txt. [pedido]', 'crear src/a.txt.')
        self.assertTrue(any('no cita su fuente' in e for e in self.verificar(spec, self.raiz)))

    def test_citar_un_adr_o_un_archivo_que_no_existe_no_pasa(self):
        spec = spec_valida('T-001', 'src/a.txt').replace(
            '- El pedido solo pide el archivo. [pedido]',
            '- Usa la base de datos. [ADR-0042]\n- Imita el servicio. [archivo: src/servicio_inventado.py]',
        )
        errores = self.verificar(spec, self.raiz)
        self.assertTrue(any('ADR-0042' in e for e in errores))
        self.assertTrue(any('servicio_inventado' in e for e in errores))

    def test_un_requisito_sin_escenario_no_pasa(self):
        spec = spec_valida('T-001', 'src/a.txt').replace(
            '- RF-001: El sistema DEBE crear src/a.txt. [pedido]',
            '- RF-001: El sistema DEBE crear src/a.txt. [pedido]\n- RF-002: El sistema DEBE avisar. [pedido]',
        )
        self.assertTrue(any('RF-002 no tiene ningún escenario' in e for e in self.verificar(spec, self.raiz)))

    def test_una_spec_de_error_exige_comportamiento_actual_esperado_y_que_no_cambia(self):
        errores = self.verificar(spec_valida('T-001', 'src/a.txt'), self.raiz, es_error=True)
        self.assertTrue(any('Comportamiento actual' in e for e in errores))
        self.assertTrue(any('Comportamiento que no cambia' in e for e in errores))


class PruebasInstaladorExistente(unittest.TestCase):
    def repo_existente(self):
        raiz = Path(tempfile.mkdtemp(prefix='existente-')) / 'tienda'
        (raiz / 'src').mkdir(parents=True)
        (raiz / 'src' / 'app.py').write_text('print("hola")\n', encoding='utf-8')
        (raiz / 'CLAUDE.md').write_text('# Reglas mías\nUsa tabs.\n', encoding='utf-8')
        (raiz / '.gitignore').write_text('node_modules/\n', encoding='utf-8')
        git(['init', '-b', 'main'], raiz)
        git(['add', '-A'], raiz)
        git(['commit', '-m', 'código existente'], raiz)
        return raiz

    def instalar(self, raiz):
        return subprocess.run(
            [sys.executable, '-m', 'create_ai_factory', '--existente', str(raiz)],
            cwd=RAIZ_PAQUETE, capture_output=True, text=True, encoding='utf-8',
        )

    def test_acopla_en_su_rama_sin_sobrescribir_lo_que_ya_existe(self):
        raiz = self.repo_existente()
        r = self.instalar(raiz)
        self.assertEqual(r.returncode, 0, r.stderr)

        self.assertEqual(git(['rev-parse', '--abbrev-ref', 'HEAD'], raiz), 'factory/acople')
        self.assertEqual(git(['log', '-1', '--format=%s'], raiz), 'chore: acoplar IA Factory')
        claude = (raiz / 'CLAUDE.md').read_text(encoding='utf-8')
        self.assertTrue(claude.startswith('# Reglas mías\nUsa tabs.'), 'tus reglas siguen intactas al inicio')
        self.assertIn('IA Factory: inicio', claude)
        gitignore = (raiz / '.gitignore').read_text(encoding='utf-8')
        self.assertIn('node_modules/', gitignore)
        self.assertIn('factory/tareas/', gitignore)
        self.assertEqual((raiz / 'src' / 'app.py').read_text(encoding='utf-8'), 'print("hola")\n')
        self.assertTrue((raiz / 'factory' / 'config.json').exists())
        self.assertTrue((raiz / '.claude' / 'agents' / 'triaje.md').exists())

    def test_no_acopla_con_cambios_sin_commit(self):
        raiz = self.repo_existente()
        (raiz / 'src' / 'app.py').write_text('cambio a medias\n', encoding='utf-8')
        r = self.instalar(raiz)
        self.assertEqual(r.returncode, 1)
        self.assertIn('sin commit', r.stderr)
        self.assertFalse((raiz / 'factory').exists())


class PruebasPuertaPlan(unittest.TestCase):
    def test_un_plan_valido_pasa(self):
        self.assertEqual(verificar_plan(PLAN_ENTREGA, PLAN), [])

    def test_una_fuente_que_no_esta_en_el_plan_no_pasa(self):
        errores = verificar_plan(PLAN_INVENTADO, PLAN)
        self.assertTrue(any('Ventas por WhatsApp' in e for e in errores))

    def test_una_cita_textual_del_plan_vale_como_fuente(self):
        entrega = {'tareas': [{**PLAN_ENTREGA['tareas'][0], 'fuente': 'modelo de datos de conversaciones'}]}
        self.assertEqual(verificar_plan(entrega, PLAN), [])

    def test_las_dependencias_en_ciclo_no_pasan(self):
        a, b = (dict(t) for t in PLAN_ENTREGA['tareas'][:2])
        a['depende_de'] = ['P2']
        errores = verificar_plan({'tareas': [a, b]}, PLAN)
        self.assertTrue(any('ciclo' in e for e in errores))

    def test_una_dependencia_que_no_existe_no_pasa(self):
        a = {**PLAN_ENTREGA['tareas'][0], 'depende_de': ['P9']}
        self.assertTrue(any('P9' in e for e in verificar_plan({'tareas': [a]}, PLAN)))

    def test_demasiadas_tareas_no_pasan(self):
        self.assertTrue(any('máximo' in e for e in verificar_plan(PLAN_ENTREGA, PLAN, max_tareas=2)))


if __name__ == '__main__':
    unittest.main()
