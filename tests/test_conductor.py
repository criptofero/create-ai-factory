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
        if agente == 'spec-writer':
            meta = {
                'modulos': c.get('modulos', [archivo_rel]),
                'depende_de': c.get('depende_de', []),
                'preguntas': c.get('preguntas', []) if n == 1 else [],
            }
            es_error = 'Origen: error' in prompt
            spec = '# Spec mala\n\n## Objetivo\nx' if n <= c.get('spec_mala_veces', 0) else spec_valida(id, archivo_rel, es_error)
            texto = f'{spec}\n\n```json\n{json.dumps(meta)}\n```'
        elif agente == 'builder':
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


if __name__ == '__main__':
    unittest.main()
