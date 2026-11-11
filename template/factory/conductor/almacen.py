"""Estado de las tareas en archivos: factory/tareas/T-xxx/. Es la única memoria de la fábrica."""
import json
import os
import re

from util import ahora, escribir_texto, leer_texto

TERMINALES = ['fusionada', 'descartada', 'planificada']
EN_CURSO = ['clasificando', 'planificando', 'escribiendo_spec', 'construyendo']
CAMINOS = ('spec', 'rapido', 'plan')


def a_json(dato):
    return json.dumps(dato, indent=2, ensure_ascii=False) + '\n'


class Almacen:
    def __init__(self, raiz):
        self.raiz = raiz
        self.dir = os.path.join(raiz, 'factory', 'tareas')
        os.makedirs(self.dir, exist_ok=True)

    def ruta(self, id, archivo=''):
        return os.path.join(self.dir, id, archivo)

    def ids(self):
        return sorted((d for d in os.listdir(self.dir) if re.fullmatch(r'T-\d+', d)), key=lambda d: int(d[2:]))

    def listar(self):
        return [self.leer(id) for id in self.ids()]

    def existe(self, id):
        return os.path.exists(self.ruta(id, 'estado.json'))

    def leer(self, id):
        if not self.existe(id):
            raise ValueError(f'No existe la tarea {id}')
        return json.loads(leer_texto(self.ruta(id, 'estado.json')))

    def guardar(self, estado):
        estado['actualizada'] = ahora()
        escribir_texto(self.ruta(estado['id'], 'estado.json'), a_json(estado))
        return estado

    def escribir(self, id, archivo, contenido):
        escribir_texto(self.ruta(id, archivo), contenido if isinstance(contenido, str) else a_json(contenido))

    def anexar(self, id, archivo, contenido):
        escribir_texto(self.ruta(id, archivo), contenido, modo='a')

    def leer_archivo(self, id, archivo):
        origen = self.ruta(id, archivo)
        return leer_texto(origen) if os.path.exists(origen) else ''

    def log(self, id, mensaje):
        self.anexar(id, 'bitacora.log', f'{ahora()} {mensaje}\n')

    def crear(self, texto, origen='tarea', depende_de=None, huella=None, camino=None, modulos=None, plan=None):
        """Crea la carpeta de una tarea en cola. Sin camino, el triaje decide si va por spec, por el
        camino rápido o si es un plan; las tareas que salen de un plan ya traen su camino."""
        depende_de = list(depende_de or [])
        if camino is not None and camino not in CAMINOS:
            raise ValueError(f'Camino desconocido: {camino}. Usa {", ".join(CAMINOS)}')
        if huella:
            abierta = next((t for t in self.listar() if t.get('huella') == huella and t['estado'] not in TERMINALES), None)
            if abierta:
                abierta['ocurrencias'] = abierta.get('ocurrencias', 1) + 1
                self.guardar(abierta)
                self.anexar(abierta['id'], 'tarea.md', f'\n## Ocurrencia {abierta["ocurrencias"]} ({ahora()})\n{texto}\n')
                self.log(abierta['id'], f'Error repetido (huella {huella}): ocurrencia {abierta["ocurrencias"]}')
                return {'id': abierta['id'], 'duplicada': True}

        ids = self.ids()
        id = f'T-{(int(ids[-1][2:]) if ids else 0) + 1:03d}'
        for dep in depende_de:
            if not self.existe(dep):
                raise ValueError(f'La dependencia {dep} no existe')
        self.escribir(
            id,
            'tarea.md',
            f'# {id}\n\n- Origen: {origen}\n- Creada: {ahora()}\n- Depende de: {", ".join(depende_de) or "—"}\n\n## Pedido\n{texto}\n',
        )
        self.guardar({
            'id': id,
            'origen': origen,
            'huella': huella,
            'ocurrencias': 1,
            'camino': camino,
            'plan': plan,
            'estado': 'en_cola',
            'paso': None,
            'depende_de': depende_de,
            'modulos': list(modulos or []),
            'vueltas': 0,
            'correcciones': None,
            'rama': None,
            'worktree': None,
            'motivo': None,
            'costo_usd': 0,
            'historial': [],
            'creada': ahora(),
        })
        self.log(id, f'Creada (origen: {origen}{f", camino: {camino}" if camino else ""})')
        return {'id': id, 'duplicada': False}

    def costo_del_dia(self, fecha=None):
        fecha = fecha or ahora()[:10]
        return sum(
            h.get('costo_usd') or 0
            for t in self.listar()
            for h in t['historial']
            if (h.get('inicio') or '').startswith(fecha)
        )
