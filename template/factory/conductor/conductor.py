"""El conductor de la IA Factory: código determinista que mueve cada tarea por el pipeline.
Los agentes no hablan entre sí; el conductor les pasa archivos y lee sus entregas."""
import asyncio
import json
import os
import re
import shutil
import time

import prompts
from almacen import CAMINOS, TERMINALES, Almacen
from puerta_plan import orden_topologico, verificar_plan
from puerta_spec import verificar_spec
from riesgo import clasificar_por_reglas
from util import (
    ahora, cola, coincide, ejecutar_shell, escribir_texto, extraer_json, git, git_seguro, huella_de_fallo, leer_texto,
    modulos_se_cruzan, quitar_bloque_meta, segundos_entre,
)


class DetenerTarea(Exception):
    pass


def cargar_config(raiz):
    def leer(f):
        return json.loads(leer_texto(os.path.join(raiz, 'factory', f)))

    return leer('config.json'), leer('riesgo.json')


class Conductor:
    def __init__(self, raiz, runner, config, riesgo, salida=print):
        self.raiz = raiz
        self.runner = runner
        self.cfg = config
        self.riesgo = riesgo
        self.salida = salida
        self.almacen = Almacen(raiz)
        self.principal = config.get('rama_principal', 'main')
        self.activas = {}
        self.cadena = asyncio.Lock()

    # ---------- utilidades de estado ----------

    def log(self, id, mensaje):
        self.almacen.log(id, mensaje)
        self.salida(f'[{id}] {mensaje}')

    def actualizar(self, id, **cambios):
        return self.almacen.guardar({**self.almacen.leer(id), **cambios})

    def volver(self, id, correcciones):
        t = self.almacen.leer(id)
        self.actualizar(id, vueltas=t['vueltas'] + 1, correcciones=correcciones)
        self.log(id, f'Vuelve al builder (vuelta {t["vueltas"] + 1}): {correcciones.split(chr(10))[0]}')

    def devolver(self, id, correcciones, huella=None):
        """Devuelve la tarea al builder, salvo que el fallo sea idéntico al de la vuelta anterior:
        repetir lo mismo no avanza, así que la tarea se detiene y pide ayuda en vez de gastar otra vuelta."""
        h = huella or huella_de_fallo(correcciones)
        if self.almacen.leer(id).get('huella_fallo') == h:
            raise DetenerTarea(f'Sin progreso: el mismo fallo se repitió en dos vueltas seguidas. {correcciones.split(chr(10))[0][:300]}')
        self.actualizar(id, huella_fallo=h)
        self.volver(id, correcciones)

    def carril(self, id):
        return os.path.join(os.path.dirname(self.raiz), f'{os.path.basename(self.raiz)}.carriles', id)

    @property
    def timeout_s(self):
        return self.cfg['timeout_minutos_por_paso'] * 60

    def limite(self, t, clave, defecto):
        """Límite según el camino de la tarea (rápido, spec o plan); si no está configurado, el general."""
        return (self.cfg.get('limites') or {}).get(t.get('camino') or 'spec', {}).get(clave, defecto)

    def minutos_de_trabajo(self, t):
        """Minutos que la tarea pasó en agentes y puertas. No cuenta el tiempo esperándote a ti."""
        return sum(segundos_entre(h.get('inicio'), h.get('fin')) for h in t['historial']) / 60

    def documento(self, id):
        """Lo que el builder y los revisores reciben como contrato: la spec, o la ficha en el camino rápido."""
        if self.almacen.leer(id).get('camino') == 'rapido':
            return 'Ficha', self.almacen.leer_archivo(id, 'ficha.md')
        return 'Spec', self.almacen.leer_archivo(id, 'spec.md')

    def diagnosticar(self, id, motivo):
        """Escribe diagnostico.md cuando una tarea se detiene: qué pasó en cada paso y qué hacer ahora."""
        t = self.almacen.leer(id)
        pasos = '\n'.join(
            f'| {h["paso"]} | {"ok" if h["ok"] else "falló"} | {segundos_entre(h.get("inicio"), h.get("fin")):.0f} s | US$ {h.get("costo_usd") or 0:.2f} |'
            for h in t['historial']
        ) or '| — | — | — | — |'
        self.almacen.escribir(id, 'diagnostico.md', f"""# Diagnóstico de {id}

**Motivo:** {motivo}

- Camino: {t.get('camino') or 'sin clasificar'} · vueltas: {t['vueltas']} · costo: US$ {t['costo_usd']:.2f} · trabajo: {self.minutos_de_trabajo(t):.1f} min

## Últimas correcciones pedidas
{t.get('correcciones') or '—'}

## Pasos
| Paso | Resultado | Duración | Costo |
|---|---|---|---|
{pasos}

## Qué puedes hacer
- Revisa `puertas.log` y `revisiones/` de esta tarea para ver el error exacto.
- Si el pedido era ambiguo, agrega detalle con `responder` cuando la tarea lo pida, o crea una tarea nueva más acotada.
- Cuando lo tengas claro: `python factory/conductor/cli.py reintentar {id}` (reinicia vueltas, tiempo y presupuesto).
- Si no vale la pena: `python factory/conductor/cli.py descartar {id}`.
""")

    # ---------- comandos ----------

    def nueva(self, texto, origen='tarea', depende_de=None, huella=None, camino=None):
        r = self.almacen.crear(texto, origen=origen, depende_de=depende_de, huella=huella, camino=camino)
        if r['duplicada']:
            self.salida(f'Error ya registrado en {r["id"]}: se sumó la ocurrencia, no se creó tarea nueva.')
        else:
            self.salida(f'Creada {r["id"]}')
        return r

    def responder(self, id, texto):
        t = self.almacen.leer(id)
        if t['estado'] != 'esperando_humano':
            raise ValueError(f'{id} no está esperando respuesta (estado: {t["estado"]})')
        self.almacen.anexar(id, 'tarea.md', f'\n## Respuesta del humano ({ahora()})\n{texto}\n')
        if t.get('volver_a') == 'spec_lista':
            self.actualizar(id, estado='spec_lista', motivo=None, correcciones=f'Respuesta del humano: {texto}')
        else:
            self.actualizar(id, estado='en_cola', motivo=None, preguntas=[])
        self.log(id, 'Respuesta registrada; vuelve a la cola')

    async def aprobar(self, id):
        t = self.almacen.leer(id)
        if t['estado'] != 'esperando_aprobacion':
            raise ValueError(f'{id} no está esperando aprobación (estado: {t["estado"]})')
        self.log(id, 'Aprobada por el humano')
        if t.get('camino') == 'plan':
            self.crear_hijas(id)
            return
        await self.en_exclusiva(lambda: self.fusionar(id))

    def rechazar(self, id, motivo):
        t = self.almacen.leer(id)
        if t['estado'] != 'esperando_aprobacion':
            raise ValueError(f'{id} no está esperando aprobación (estado: {t["estado"]})')
        if t.get('camino') == 'plan':
            self.almacen.anexar(id, 'tarea.md', f'\n## El humano rechazó el plan propuesto ({ahora()})\n{motivo}\n')
            self.actualizar(id, estado='en_cola', motivo=None, vueltas=t['vueltas'] + 1)
            self.log(id, 'Plan rechazado: vuelve al planificador con tu motivo')
            return
        self.volver(id, f'El humano rechazó el cambio: {motivo}')
        self.actualizar(id, estado='spec_lista', motivo=None, revisores_aprobaron=[], revision_previa={})

    def reintentar(self, id):
        t = self.almacen.leer(id)
        if t['estado'] != 'detenida':
            raise ValueError(f'{id} no está detenida (estado: {t["estado"]})')
        listo = t.get('camino') in ('spec', 'rapido') and self.documento(id)[1].strip()
        self.actualizar(
            id, estado='spec_lista' if listo else 'en_cola', vueltas=0, motivo=None, huella_fallo=None, rondas_preguntas=0,
            costo_base=t['costo_usd'], minutos_base=self.minutos_de_trabajo(t),
        )
        self.log(id, 'Reintento: vueltas, tiempo y presupuesto reiniciados')

    def descartar(self, id):
        t = self.almacen.leer(id)
        self.limpiar_carril(t)
        self.actualizar(id, estado='descartada', motivo='Descartada por el humano')
        self.log(id, 'Descartada')

    # ---------- planificador ----------

    def recuperar(self):
        for t in self.almacen.listar():
            if t['estado'] in ('clasificando', 'planificando', 'escribiendo_spec'):
                self.actualizar(t['id'], estado='en_cola')
            if t['estado'] == 'construyendo':
                self.actualizar(t['id'], estado='spec_lista')

    def dependencias(self, t):
        pendientes = []
        for dep in t['depende_de']:
            d = self.almacen.leer(dep)
            if d['estado'] == 'descartada':
                return dep, pendientes
            if d['estado'] != 'fusionada':
                pendientes.append(dep)
        return None, pendientes

    def choque_de_modulos(self, t, tareas):
        """Una tarea con módulos en uso por otra que aún no está en main debe esperar."""
        return next(
            (
                o for o in tareas
                if o['id'] != t['id']
                and o['estado'] in ('construyendo', 'esperando_aprobacion', 'esperando_fusion')
                and modulos_se_cruzan(t['modulos'], o['modulos'])
            ),
            None,
        )

    def espera_por(self, t, motivo):
        if t.get('motivo') != motivo:
            self.actualizar(t['id'], motivo=motivo)

    def lanzar(self, id, trabajo):
        async def envoltura():
            try:
                await trabajo
            except DetenerTarea as e:
                self.actualizar(id, estado='detenida', motivo=str(e))
                self.diagnosticar(id, str(e))
                self.log(id, f'Detenida: {e} · detalle en factory/tareas/{id}/diagnostico.md')
            except Exception as e:
                motivo = f'Error inesperado: {type(e).__name__}: {e}'
                self.actualizar(id, estado='detenida', motivo=motivo)
                self.diagnosticar(id, motivo)
                self.log(id, f'Detenida: {motivo}')
            finally:
                self.activas.pop(id, None)

        self.activas[id] = asyncio.create_task(envoltura())

    async def correr(self):
        self.recuperar()
        aviso_presupuesto = False
        fusiones_intentadas = set()
        while True:
            tareas = self.almacen.listar()
            diario_agotado = self.almacen.costo_del_dia() >= self.cfg['presupuesto_usd_diario']
            if diario_agotado and not aviso_presupuesto:
                self.salida(f'Presupuesto diario agotado (US$ {self.cfg["presupuesto_usd_diario"]}). No se inician pasos nuevos hoy.')
                aviso_presupuesto = True

            listas_sin_lanzar = False
            for t in [] if diario_agotado else tareas:
                if len(self.activas) >= self.cfg['max_carriles']:
                    break
                id = t['id']
                if id in self.activas:
                    continue

                if t['estado'] in ('en_cola', 'bloqueada'):
                    fallo, pendientes = self.dependencias(t)
                    if fallo:
                        self.espera_por(t, f'La dependencia {fallo} fue descartada: revisa o descarta esta tarea')
                        continue
                    if pendientes:
                        if t['estado'] != 'bloqueada':
                            self.actualizar(id, estado='bloqueada')
                        self.espera_por(self.almacen.leer(id), f'Espera a que se fusione {", ".join(pendientes)}')
                        continue
                    camino = t.get('camino')
                    if camino is None:
                        self.actualizar(id, estado='clasificando', paso='triaje', motivo=None)
                        self.lanzar(id, self.fase_triaje(id))
                    elif camino == 'plan':
                        self.actualizar(id, estado='planificando', paso='planificador', motivo=None)
                        self.lanzar(id, self.fase_plan(id))
                    elif t.get('plan') and not self.cfg['puertas']:
                        self.espera_por(t, 'Espera: el proyecto aún no tiene stack ni puertas. Ejecuta /iniciar-proyecto')
                    elif camino == 'rapido':
                        if not self.almacen.leer_archivo(id, 'ficha.md').strip():
                            self.escribir_ficha(id, {'objetivo': self.almacen.leer_archivo(id, 'tarea.md').split('## Pedido\n')[-1].strip()})
                        self.actualizar(id, estado='spec_lista', paso=None, motivo=None)
                        self.log(id, 'Camino rápido: lista para construir con su ficha')
                        listas_sin_lanzar = True
                        continue
                    else:
                        self.actualizar(id, estado='escribiendo_spec', paso='spec-writer', motivo=None)
                        self.lanzar(id, self.fase_spec(id))
                elif t['estado'] == 'spec_lista':
                    _, pendientes = self.dependencias(t)
                    if pendientes:
                        self.espera_por(t, f'Espera a que se fusione {", ".join(pendientes)}')
                        continue
                    choque = self.choque_de_modulos(t, self.almacen.listar())
                    if choque:
                        self.espera_por(t, f'Espera: {choque["id"]} está tocando los mismos módulos')
                        continue
                    self.actualizar(id, estado='construyendo', motivo=None)
                    self.lanzar(id, self.fase_construccion(id))
                elif t['estado'] == 'esperando_fusion' and id not in fusiones_intentadas:
                    fusiones_intentadas.add(id)
                    self.lanzar(id, self.en_exclusiva(lambda id=id: self.fusionar(id)))

            if not self.activas:
                if listas_sin_lanzar:
                    continue
                break
            await asyncio.wait(list(self.activas.values()), return_when=asyncio.FIRST_COMPLETED)
        return self.almacen.listar()

    # ---------- pasos ----------

    def contexto_fijo(self, agente, t):
        """Arma el método (skills) y el proceso del brain que el agente recibe en cada invocación.
        Se inyecta desde el código para que ningún agente dependa de decidir leerlos."""
        a = self.cfg['agentes'].get(agente, {})
        skills = list(a.get('skills', []))
        if t.get('origen') == 'error':
            skills += a.get('skills_si_error', [])
        partes = []
        for nombre in skills:
            ruta = os.path.join(self.raiz, '.claude', 'skills', nombre, 'SKILL.md')
            if not os.path.exists(ruta):
                raise DetenerTarea(f'Falta la skill {nombre} del agente {agente} en .claude/skills/{nombre}/SKILL.md')
            cuerpo = re.sub(r'\A---\n.*?\n---\n', '', leer_texto(ruta), flags=re.S).strip()
            partes.append(f'# Tu método: skill `{nombre}`\n\n{cuerpo}')
        for relativa in a.get('contexto', []):
            ruta = os.path.join(self.raiz, relativa)
            if not os.path.exists(ruta):
                raise DetenerTarea(f'Falta {relativa}, que el agente {agente} debe recibir')
            partes.append(f'# Documento del proyecto: `{relativa}`\n\n{leer_texto(ruta).strip()}')
        if not partes:
            return ''
        return '\n\n---\n\n'.join(partes) + '\n\n---\n\n# Tu tarea ahora\n\n'

    async def ejecutar_paso(self, id, agente, prompt, cwd):
        t = self.almacen.leer(id)
        presupuesto = self.limite(t, 'presupuesto_usd', self.cfg['presupuesto_usd_por_tarea'])
        restante = presupuesto - (t['costo_usd'] - t.get('costo_base', 0))
        if restante <= 0:
            raise DetenerTarea(f'Presupuesto de la tarea agotado (US$ {presupuesto} en el camino {t.get("camino") or "spec"})')
        timeout = self.timeout_s
        max_minutos = self.limite(t, 'max_minutos', None)
        if max_minutos:
            usados = self.minutos_de_trabajo(t) - t.get('minutos_base', 0)
            if usados >= max_minutos:
                raise DetenerTarea(f'Superó {max_minutos} minutos de trabajo en el camino {t.get("camino") or "spec"}')
            timeout = min(timeout, (max_minutos - usados) * 60)
        a = self.cfg['agentes'].get(agente, {})
        prompt = self.contexto_fijo(agente, t) + prompt
        inicio = ahora()
        self.log(id, f'→ {agente}')
        r = await self.runner(
            agente=agente,
            modelo=a.get('modelo'),
            prompt=prompt,
            cwd=cwd,
            herramientas=a.get('herramientas', []),
            prohibidas=a.get('prohibidas', []),
            presupuesto_usd=restante,
            timeout_s=timeout,
        )
        costo = r.get('costo_usd') or 0
        actual = self.almacen.leer(id)
        actual['costo_usd'] += costo
        actual['historial'].append({'paso': agente, 'inicio': inicio, 'fin': ahora(), 'ok': r['ok'], 'costo_usd': costo, 'tokens': r.get('tokens')})
        self.almacen.guardar(actual)
        self.log(id, f'← {agente} {"ok" if r["ok"] else "FALLÓ"} (US$ {costo:.4f})')
        if not r['ok']:
            raise DetenerTarea(f'El agente {agente} falló: {(r.get("texto") or "")[:500]}')
        return r['texto']

    def crea_ciclo(self, id, deps):
        def visitar(actual, vistos):
            if actual == id:
                return True
            if actual in vistos or not self.almacen.existe(actual):
                return False
            vistos.add(actual)
            return any(visitar(d, vistos) for d in self.almacen.leer(actual)['depende_de'])

        return [d for d in deps if visitar(d, set())]

    def pedido(self, id):
        partes = self.almacen.leer_archivo(id, 'tarea.md').split('## Pedido\n')
        return partes[1].split('\n')[0][:120] if len(partes) > 1 else ''

    def abiertas(self, id):
        """Las otras tareas que no han terminado, para detectar dependencias y no pisar módulos."""
        return [
            {'id': o['id'], 'estado': o['estado'], 'modulos': o['modulos'], 'pedido': self.pedido(o['id'])}
            for o in self.almacen.listar()
            if o['id'] != id and o['estado'] not in TERMINALES
        ]

    async def fase_triaje(self, id):
        """Decide con un agente barato si la tarea necesita spec, va por el camino rápido o es un plan.
        Ante una respuesta inválida, el camino seguro es la spec."""
        tarea = self.almacen.leer_archivo(id, 'tarea.md')
        texto = await self.ejecutar_paso(id, 'triaje', prompts.triaje(id, tarea, self.abiertas(id)), self.raiz)
        j = extraer_json(texto)
        j = j if isinstance(j, dict) else {}
        camino = j.get('camino') if j.get('camino') in CAMINOS else 'spec'
        motivo = j.get('motivo') or 'Respuesta del triaje no válida: se usa el camino seguro (spec)'
        modulos = j.get('modulos') if isinstance(j.get('modulos'), list) else []
        self.almacen.escribir(id, 'triaje.json', {**j, 'camino': camino})
        self.log(id, f'Triaje: camino {camino} · {motivo}')
        if camino == 'rapido':
            self.escribir_ficha(id, j.get('ficha') if isinstance(j.get('ficha'), dict) else {})
            self.actualizar(id, camino='rapido', modulos=modulos, estado='spec_lista', paso=None)
        else:
            self.actualizar(id, camino=camino, modulos=modulos, estado='en_cola', paso=None)

    def escribir_ficha(self, id, ficha):
        """La ficha es el contrato corto del camino rápido: qué cambiar y cómo saber que quedó bien."""
        pedido = self.almacen.leer_archivo(id, 'tarea.md').split('## Pedido\n')[-1].strip()
        criterios = [c for c in ficha.get('criterios') or [] if isinstance(c, str) and c.strip()]
        partes = [
            f'# Ficha {id} — {self.pedido(id)[:80]}',
            f'## Objetivo\n{(ficha.get("objetivo") or pedido).strip()}',
            '## Criterios de aceptación\n' + ('\n'.join(f'- {c}' for c in criterios) or '- Lo que pide el objetivo funciona y nada más cambia.'),
        ]
        if ficha.get('comportamiento_actual') or ficha.get('comportamiento_esperado'):
            partes.append(f'## Comportamiento actual\n{ficha.get("comportamiento_actual") or "—"}')
            partes.append(f'## Comportamiento esperado\n{ficha.get("comportamiento_esperado") or "—"}')
        partes.append(f'## Pedido original\n{pedido}')
        self.almacen.escribir(id, 'ficha.md', '\n\n'.join(partes) + '\n')

    async def fase_plan(self, id):
        """Descompone un plan en un grafo de tareas. La puerta de plan revisa el grafo y las fuentes;
        después el humano aprueba antes de que se cree cualquier tarea."""
        # Solo lo que escribiste cuenta como fuente: no los encabezados que agrega la fábrica.
        plan = self.almacen.leer_archivo(id, 'tarea.md').split('## Pedido\n', 1)[-1]
        abiertas = self.abiertas(id)
        errores, anterior, intento = None, None, 0
        while True:
            texto = await self.ejecutar_paso(id, 'planificador', prompts.planificador(id, plan, abiertas, errores, anterior), self.raiz)
            entrega = extraer_json(texto)
            preguntas = [p for p in (entrega or {}).get('preguntas') or [] if p] if isinstance(entrega, dict) else []
            if preguntas:
                self.preguntar(id, preguntas, 'planificador', volver_a='en_cola')
                return
            errores = verificar_plan(entrega, plan, self.cfg.get('max_tareas_por_plan', 40))
            self.registrar_historial(id, 'puerta:plan', not errores)
            if not errores:
                break
            intento += 1
            self.almacen.escribir(id, f'puerta-plan-v{intento}.md', '\n'.join(f'- {e}' for e in errores) + '\n')
            if intento > self.cfg.get('max_vueltas_spec', 2):
                raise DetenerTarea(f'El plan no pasó la puerta de plan tras {intento} intentos: {errores[0]}')
            self.log(id, f'Puerta de plan FALLÓ ({len(errores)} errores); vuelve al planificador')
            anterior = json.dumps(entrega, ensure_ascii=False, indent=2)

        tareas = entrega['tareas']
        self.almacen.escribir(id, 'plan.json', entrega)
        filas = '\n'.join(
            f'| {x["clave"]} | {x["titulo"]} | {x["camino"]} | {", ".join(x.get("depende_de") or []) or "—"} | {", ".join(x["modulos"]) or "—"} | {x["fuente"]} |'
            for x in orden_topologico(tareas)
        )
        self.almacen.escribir(id, 'plan-propuesto.md', f"""# Plan propuesto para {id}

{len(tareas)} tareas. Revisa el orden y las dependencias; al aprobar se crean todas en la fábrica.

| Clave | Título | Camino | Depende de | Módulos | Fuente en el plan |
|---|---|---|---|---|---|
{filas}

Aprobar: `python factory/conductor/cli.py aprobar {id}` · Rechazar: `python factory/conductor/cli.py rechazar {id} "motivo"`
""")
        self.actualizar(
            id, estado='esperando_aprobacion', paso=None,
            motivo=f'Plan con {len(tareas)} tareas: revisa factory/tareas/{id}/plan-propuesto.md y aprueba o rechaza',
        )
        self.log(id, f'Plan listo ({len(tareas)} tareas). Esperando tu aprobación')

    def crear_hijas(self, id):
        """Crea las tareas del plan aprobado en orden de dependencias, con IDs reales y su camino ya decidido."""
        entrega = json.loads(self.almacen.leer_archivo(id, 'plan.json'))
        ids = {}
        for x in orden_topologico(entrega['tareas']):
            pedido = (
                f'{x["titulo"]}\n\n{x["pedido"]}\n\n'
                f'Sale del plan de {id}, sección «{x["fuente"]}». El plan completo está en factory/tareas/{id}/tarea.md.'
            )
            r = self.almacen.crear(
                pedido, origen=f'plan {id}', depende_de=[ids[d] for d in x.get('depende_de') or []],
                camino=x['camino'], modulos=x.get('modulos') or [], plan=id,
            )
            ids[x['clave']] = r['id']
        self.almacen.escribir(id, 'tareas-creadas.json', ids)
        self.actualizar(id, estado='planificada', paso=None, motivo=None, hijas=list(ids.values()))
        self.log(id, f'Plan aprobado: se crearon {len(ids)} tareas ({", ".join(ids.values())})')

    def preguntar(self, id, preguntas, paso, volver_a):
        """Deja la tarea esperando tus respuestas. Tras dos rondas de preguntas se detiene: si después de
        responder dos veces sigue sin estar claro, el pedido necesita reescribirse."""
        t = self.almacen.leer(id)
        rondas = t.get('rondas_preguntas', 0)
        if rondas >= self.cfg.get('max_rondas_preguntas', 2):
            raise DetenerTarea(f'Sigue con preguntas después de {rondas} rondas de respuestas. Reescribe el pedido con más detalle.')
        # Los agentes a veces ya numeran sus preguntas: se quita su número para no mostrar "1. 1.".
        limpias = [re.sub(r'^\s*\d+[.)]\s*', '', p) for p in preguntas]
        lista = '\n'.join(f'{i}. {p}' for i, p in enumerate(limpias, 1))
        self.almacen.escribir(id, 'preguntas.md', f'# Preguntas de {id}\n\n{lista}\n')
        self.actualizar(
            id, estado='esperando_humano', paso=paso, motivo=f'{len(preguntas)} preguntas: responde con responder {id} "…"',
            preguntas=preguntas, volver_a=volver_a, rondas_preguntas=rondas + 1,
        )
        self.log(id, f'Esperando respuesta del humano ({len(preguntas)} preguntas)')

    async def fase_spec(self, id):
        t = self.almacen.leer(id)
        abiertas = self.abiertas(id)
        tarea = self.almacen.leer_archivo(id, 'tarea.md')
        prompt = prompts.spec(id, tarea, abiertas)
        vuelta_spec = 0
        while True:
            texto = await self.ejecutar_paso(id, 'spec-writer', prompt, self.raiz)
            meta = extraer_json(texto)
            if not isinstance(meta, dict) or not isinstance(meta.get('modulos'), list):
                raise DetenerTarea('La spec no trae el bloque JSON de metadatos (modulos, depende_de, preguntas)')
            spec = quitar_bloque_meta(texto)
            self.almacen.escribir(id, 'spec.md', f'{spec}\n')
            if [p for p in meta.get('preguntas') or [] if p]:
                break
            errores = verificar_spec(spec, self.raiz, es_error=t.get('origen') == 'error')
            self.registrar_historial(id, 'puerta:spec', not errores)
            if not errores:
                self.log(id, 'Puerta de spec ok')
                break
            vuelta_spec += 1
            self.almacen.escribir(id, f'puerta-spec-v{vuelta_spec}.md', '\n'.join(f'- {e}' for e in errores) + '\n')
            if vuelta_spec > self.cfg.get('max_vueltas_spec', 2):
                raise DetenerTarea(f'La spec no pasó la puerta de spec tras {vuelta_spec} intentos: {errores[0]}')
            self.log(id, f'Puerta de spec FALLÓ ({len(errores)} errores); la spec vuelve al spec-writer')
            prompt = prompts.spec_correccion(id, tarea, abiertas, spec, errores)

        nuevas = [d for d in meta.get('depende_de') or [] if d != id and self.almacen.existe(d) and d not in t['depende_de']]
        ciclicas = self.crea_ciclo(id, nuevas)
        if ciclicas:
            self.log(id, f'Se ignoran dependencias que crearían un ciclo: {", ".join(ciclicas)}')
        depende_de = t['depende_de'] + [d for d in nuevas if d not in ciclicas]

        preguntas = [p for p in meta.get('preguntas') or [] if p]
        if preguntas:
            self.actualizar(id, depende_de=depende_de, modulos=meta['modulos'])
            self.preguntar(id, preguntas, 'spec-writer', volver_a='en_cola')
            return
        self.actualizar(id, estado='spec_lista', paso=None, depende_de=depende_de, modulos=meta['modulos'])
        self.log(id, f'Spec lista · módulos: {", ".join(meta["modulos"]) or "—"}')

    def registrar_historial(self, id, paso, ok):
        """Anota en el historial de la tarea un paso de código (sin costo), como una puerta."""
        t = self.almacen.leer(id)
        t['historial'].append({'paso': paso, 'inicio': ahora(), 'fin': ahora(), 'ok': ok, 'costo_usd': 0, 'tokens': None})
        self.almacen.guardar(t)

    def preparar_carril(self, id):
        rama = f'factory/{id}'
        wt = self.carril(id)
        if not os.path.exists(wt):
            os.makedirs(os.path.dirname(wt), exist_ok=True)
            existe_rama = git_seguro(['rev-parse', '--verify', rama], self.raiz)['ok']
            git(['worktree', 'add', wt, rama] if existe_rama else ['worktree', 'add', '-b', rama, wt, self.principal], self.raiz)
        self.actualizar(id, rama=rama, worktree=wt)
        return rama, wt

    def limpiar_carril(self, t):
        if t.get('worktree') and os.path.exists(t['worktree']):
            git_seguro(['worktree', 'remove', '--force', t['worktree']], self.raiz)
        if t.get('rama'):
            git_seguro(['branch', '-D', t['rama']], self.raiz)

    def commit_pendiente(self, id, wt):
        if git(['status', '--porcelain'], wt):
            git(['add', '-A'], wt)
            git(['commit', '-m', f'{id}: cambios del builder'], wt)

    def cambios(self, wt):
        archivos = [a for a in git(['diff', '--name-only', f'{self.principal}...HEAD'], wt).splitlines() if a]
        lineas = 0
        for l in git(['diff', '--numstat', f'{self.principal}...HEAD'], wt).splitlines():
            mas, menos = (l.split('\t') + ['', ''])[:2]
            lineas += (int(mas) if mas.isdigit() else 0) + (int(menos) if menos.isdigit() else 0)
        return archivos, lineas

    def diff(self, wt):
        completo = git(['diff', f'{self.principal}...HEAD'], wt)
        maximo = self.cfg['max_caracteres_diff_en_prompt']
        return (completo[:maximo], True) if len(completo) > maximo else (completo, False)

    async def fase_construccion(self, id):
        rama, wt = self.preparar_carril(id)
        rotulo, spec = self.documento(id)
        rapido = rotulo == 'Ficha'

        while True:
            t = self.almacen.leer(id)
            max_vueltas = self.limite(t, 'max_vueltas', self.cfg['max_vueltas'])
            if t['vueltas'] > max_vueltas:
                ultima = (t.get('correcciones') or '').split('\n')[0]
                raise DetenerTarea(f'Superó {max_vueltas} vueltas de corrección. Última: {ultima}')

            self.actualizar(id, paso='builder')
            texto_builder = await self.ejecutar_paso(
                id, 'builder', prompts.builder(id, spec, rama, t.get('correcciones'), self.cfg['puertas'], rapido), wt,
            )
            entrega = extraer_json(texto_builder)
            if rapido and isinstance(entrega, dict) and entrega.get('estado') == 'necesita_spec':
                self.limpiar_carril(self.almacen.leer(id))
                self.actualizar(
                    id, camino='spec', estado='en_cola', paso=None, rama=None, worktree=None, vueltas=0,
                    correcciones=None, huella_fallo=None, motivo=None, revisores_aprobaron=[], revision_previa={},
                )
                self.log(id, f'El builder pidió spec: {entrega.get("motivo") or "el cambio es más grande de lo que parecía"}. Pasa al camino spec')
                return
            if isinstance(entrega, dict) and entrega.get('estado') == 'bloqueado':
                self.actualizar(
                    id, estado='esperando_humano', paso='builder',
                    motivo=entrega.get('motivo') or 'El builder no pudo continuar', volver_a='spec_lista',
                )
                self.log(id, f'Builder bloqueado: {entrega.get("motivo")}')
                return
            self.commit_pendiente(id, wt)
            self.actualizar(id, correcciones=None)

            archivos, _ = self.cambios(wt)
            if not archivos:
                self.devolver(id, f'No hay cambios en la rama respecto a main. Implementa la {rotulo.lower()} y haz commit.')
                continue

            tdd = await self.verificar_tdd(id, wt, rama, archivos)
            if not tdd['ok']:
                self.devolver(id, f'No se siguió TDD. {tdd["detalle"]}')
                continue

            puertas = await self.puertas(id, wt)
            if not puertas['ok']:
                self.devolver(id, f'Fallaron las puertas deterministas. Corrige sin tocar los tests existentes:\n{puertas["detalle"]}')
                continue

            revision = await self.revisar(id, spec, wt, archivos, rotulo)
            if not revision['ok']:
                self.devolver(id, f'Los revisores pidieron correcciones:\n{revision["instrucciones"]}', revision.get('huella'))
                continue

            resultado = await self.en_exclusiva(lambda: self.integrar(id, wt, spec, rotulo))
            if resultado == 'corregir':
                self.actualizar(id, estado='construyendo')
                continue
            return

    async def verificar_tdd(self, id, wt, rama, archivos):
        """Puerta TDD: comprueba en los commits del builder que hubo un commit rojo solo con tests,
        antes de cualquier código, y que esos tests de verdad fallaban en ese commit."""
        cfg = self.cfg.get('tdd') or {}
        t = self.almacen.leer(id)
        if not cfg.get('activo') or t.get('tdd_ok'):
            return {'ok': True}
        rutas_tests = cfg.get('rutas_tests', [])
        menores = self.riesgo.get('menor', [])

        def es_codigo(f):
            return not coincide(f, rutas_tests) and not coincide(f, menores)

        if not any(es_codigo(a) for a in archivos):
            self.log(id, 'Puerta TDD: no aplica (el cambio no toca código de producción)')
            self.actualizar(id, tdd_ok=True)
            return {'ok': True}

        rojo = None
        for commit in git(['rev-list', '--reverse', '--no-merges', f'{self.principal}..HEAD'], wt).split():
            tocados = [f for f in git(['diff-tree', '--no-commit-id', '--name-only', '-r', commit], wt).splitlines() if f]
            codigo = [f for f in tocados if es_codigo(f)]
            if codigo:
                return self.rechazar_tdd(id, wt, (
                    f'El commit {commit[:7]} agrega código de producción ({", ".join(codigo[:5])}) antes de un commit rojo '
                    'solo con tests.'
                ))
            if any(coincide(f, rutas_tests) for f in tocados):
                rojo = commit
                break
        if not rojo:
            return self.rechazar_tdd(id, wt, 'No hay ningún commit con tests.')

        puerta = next((p for p in self.cfg['puertas'] if p['nombre'] == cfg.get('puerta')), None)
        if puerta:
            git(['checkout', '--quiet', '--detach', rojo], wt)
            try:
                r = await ejecutar_shell(puerta['comando'], wt, self.timeout_s)
            finally:
                git(['checkout', '--quiet', rama], wt)
            self.almacen.anexar(id, 'puertas.log', f'\n== {ahora()} tdd: {puerta["comando"]} en el commit rojo {rojo[:7]} → {"pasó" if r["ok"] else "falló (esperado)"}\n{r["salida"]}\n')
            if r['ok']:
                return self.rechazar_tdd(id, wt, (
                    f'Los tests del commit rojo {rojo[:7]} ya pasaban sin el código nuevo: no prueban el comportamiento que pide la spec.'
                ))
        else:
            self.log(id, f'AVISO: no hay una puerta llamada "{cfg.get("puerta")}"; la puerta TDD solo revisó el orden de los commits.')
        self.registrar_historial(id, 'puerta:tdd', True)
        self.actualizar(id, tdd_ok=True)
        self.log(id, f'Puerta TDD ok (commit rojo {rojo[:7]})')
        return {'ok': True}

    def rechazar_tdd(self, id, wt, motivo):
        """Descarta el trabajo de la rama cuando no se siguió TDD: el orden de los commits no se puede corregir
        después, así que el builder vuelve a empezar desde main."""
        base = git(['merge-base', self.principal, 'HEAD'], wt)
        git(['reset', '--quiet', '--hard', base], wt)
        git(['clean', '--quiet', '-fd'], wt)
        self.registrar_historial(id, 'puerta:tdd', False)
        return {'ok': False, 'detalle': (
            f'{motivo} Se descartó el trabajo de la rama y empiezas de nuevo desde {self.principal}: '
            'primero un commit solo con el test que falla ("T-xxx: rojo - …") y después el código ("T-xxx: verde - …").'
        )}

    async def puertas(self, id, wt):
        self.actualizar(id, paso='puertas')
        if not self.cfg['puertas']:
            self.log(id, 'AVISO: no hay puertas configuradas (ejecuta /iniciar-proyecto). Se continúa sin verificación determinista.')
            return {'ok': True}
        for p in self.cfg['puertas']:
            inicio = ahora()
            r = await ejecutar_shell(p['comando'], wt, self.timeout_s)
            self.almacen.anexar(id, 'puertas.log', f'\n== {inicio} {p["nombre"]}: {p["comando"]} → {"ok" if r["ok"] else "FALLÓ"}\n{r["salida"]}\n')
            t = self.almacen.leer(id)
            t['historial'].append({'paso': f'puerta:{p["nombre"]}', 'inicio': inicio, 'fin': ahora(), 'ok': r['ok'], 'costo_usd': 0, 'tokens': None})
            self.almacen.guardar(t)
            if not r['ok']:
                self.log(id, f'Puerta {p["nombre"]} FALLÓ')
                return {'ok': False, 'detalle': f'{p["nombre"]} (`{p["comando"]}`):\n{cola(r["salida"])}'}
        self.log(id, 'Puertas ok')
        return {'ok': True}

    async def revisar(self, id, spec, wt, archivos, rotulo='Spec'):
        """Primera revisión: todos los revisores que aplican. Desde la segunda, los que ya aprobaron no se repiten
        y los que rechazaron solo verifican sus hallazgos anteriores; algo nuevo bloquea solo si es grave.
        Así los revisores no mueven la meta en cada vuelta."""
        self.actualizar(id, paso='revisores')
        t = self.almacen.leer(id)
        vuelta = t['vueltas']
        previa = t.get('revision_previa') or {}
        aprobaron = set(t.get('revisores_aprobaron') or [])
        diff, truncado = self.diff(wt)
        elegidos = [
            nombre for nombre, r in self.cfg['revisores'].items()
            if (r.get('siempre') or any(coincide(a, r.get('rutas', [])) for a in archivos)) and nombre not in aprobaron
        ]
        if not elegidos:
            self.log(id, 'Todos los revisores ya habían aprobado')
            return {'ok': True}
        self.log(id, f'Revisores: {", ".join(f"{n} (verificación)" if n in previa else n for n in elegidos)}')

        async def revisar_con(nombre):
            if nombre in previa:
                prompt = prompts.revisor_verificacion(id, spec, diff, truncado, self.principal, previa[nombre], rotulo)
            else:
                prompt = prompts.revisor(id, spec, diff, truncado, self.principal, rotulo)
            texto = await self.ejecutar_paso(id, nombre, prompt, wt)
            v = extraer_json(texto)
            if not isinstance(v, dict) or not isinstance(v.get('aprobado'), bool):
                raise DetenerTarea(f'{nombre} no entregó un veredicto JSON válido')
            hallazgos = [h for h in v.get('hallazgos') or [] if isinstance(h, dict)]
            if nombre in previa:
                # En verificación solo bloquea lo anterior sin corregir o algo nuevo de gravedad alta.
                bloqueantes = [h for h in hallazgos if h.get('previo') or h.get('gravedad') == 'alta']
            else:
                bloqueantes = [h for h in hallazgos if h.get('gravedad') in ('alta', 'media')]
            notas = [h for h in hallazgos if h not in bloqueantes]
            if notas:
                self.almacen.anexar(id, 'notas.md', ''.join(
                    f'- ({nombre}, vuelta {vuelta}) {h.get("archivo", "")}: {h.get("detalle", "")}\n' for h in notas
                ))
            v = {**v, 'aprobado': not bloqueantes, 'hallazgos': bloqueantes}
            self.almacen.escribir(id, f'revisiones/v{vuelta}-{nombre}.json', v)
            return {'revisor': nombre, **v}

        veredictos = await asyncio.gather(*(revisar_con(n) for n in elegidos))
        aprobaron |= {v['revisor'] for v in veredictos if v['aprobado']}
        rechazos = {v['revisor']: v['hallazgos'] for v in veredictos if not v['aprobado']}
        self.actualizar(id, revisores_aprobaron=sorted(aprobaron), revision_previa=rechazos)

        if not rechazos:
            self.log(id, 'Todos los revisores aprobaron')
            return {'ok': True}

        self.actualizar(id, paso='approver')
        texto = await self.ejecutar_paso(id, 'approver', prompts.approver(id, spec, list(veredictos), rotulo), wt)
        decision = extraer_json(texto)
        if not isinstance(decision, dict) or decision.get('decision') not in ('aprobar', 'corregir'):
            raise DetenerTarea('El approver no entregó una decisión JSON válida')
        self.almacen.escribir(id, f'revisiones/v{vuelta}-approver.json', decision)
        if decision['decision'] == 'aprobar':
            self.actualizar(id, revisores_aprobaron=sorted(aprobaron | set(rechazos)), revision_previa={})
            self.log(id, 'El approver descartó los rechazos como falsos positivos')
            return {'ok': True}
        huella = huella_de_fallo('|'.join(sorted(
            f'{r}:{str(h.get("archivo", "")).split(":")[0]}:{h.get("regla") or str(h.get("detalle", ""))[:80]}'
            for r, hs in rechazos.items() for h in hs
        )))
        return {'ok': False, 'instrucciones': '\n'.join(decision.get('instrucciones') or []), 'huella': huella}

    async def en_exclusiva(self, trabajo):
        """Integración y fusión van de a una (en este proceso y entre procesos) para que main no cambie a mitad de camino."""
        async with self.cadena:
            candado = os.path.join(self.almacen.dir, '.integracion.lock')
            while True:
                try:
                    os.mkdir(candado)
                    break
                except OSError:
                    try:
                        if time.time() - os.stat(candado).st_mtime > 15 * 60:
                            shutil.rmtree(candado, ignore_errors=True)
                    except OSError:
                        pass
                    await asyncio.sleep(0.5)
            try:
                return await trabajo()
            finally:
                shutil.rmtree(candado, ignore_errors=True)

    async def integrar(self, id, wt, spec, rotulo='Spec'):
        self.actualizar(id, paso='integracion')
        merge = git_seguro(['merge', '--no-edit', self.principal], wt)
        if not merge['ok']:
            conflictos = git_seguro(['diff', '--name-only', '--diff-filter=U'], wt)['salida']
            self.volver(id, f'Hay conflictos al traer los cambios de {self.principal} a tu rama. Resuélvelos conservando ambos cambios y haz commit:\n{conflictos}')
            return 'corregir'
        if not re.search(r'Already up to date|Ya está actualizado', merge['salida'], re.I):
            self.log(id, f'Se trajeron cambios de {self.principal}; se repiten las puertas')
            puertas = await self.puertas(id, wt)
            if not puertas['ok']:
                self.volver(id, f'Tras integrar {self.principal}, fallaron las puertas:\n{puertas["detalle"]}')
                return 'corregir'

        self.actualizar(id, paso='riesgo')
        archivos, lineas = self.cambios(wt)
        riesgo = clasificar_por_reglas(archivos, lineas, self.riesgo)
        if not riesgo:
            diff, truncado = self.diff(wt)
            texto = await self.ejecutar_paso(id, 'clasificador-riesgo', prompts.clasificador(id, spec, archivos, lineas, diff, truncado, rotulo), wt)
            j = extraer_json(texto)
            j = j if isinstance(j, dict) else {}
            riesgo = {
                'nivel': 'menor' if j.get('nivel') == 'menor' else 'critico',
                'motivo': j.get('motivo') or 'Respuesta no válida del clasificador: se trata como crítico',
                'decidido_por': 'agente',
            }
        self.almacen.escribir(id, 'riesgo.json', {**riesgo, 'archivos': archivos, 'lineas': lineas})
        self.log(id, f'Riesgo {riesgo["nivel"]} ({riesgo["decidido_por"]}): {riesgo["motivo"]}')

        if riesgo['nivel'] == 'menor':
            return await self.fusionar(id)
        self.actualizar(id, estado='esperando_aprobacion', paso=None, motivo=f'Riesgo crítico: {riesgo["motivo"]}')
        self.log(id, f'Esperando tu aprobación. Revisa la rama {self.almacen.leer(id)["rama"]} y ejecuta: aprobar {id} | rechazar {id} "motivo"')
        return 'espera'

    async def fusionar(self, id):
        t = self.almacen.leer(id)
        actual = git(['rev-parse', '--abbrev-ref', 'HEAD'], self.raiz)
        sucio = git(['status', '--porcelain', '--untracked-files=no'], self.raiz)
        if actual != self.principal or sucio:
            self.actualizar(
                id, estado='esperando_fusion',
                motivo=f'Para fusionar, la carpeta principal debe estar en {self.principal} y sin cambios sin commit. Corrígelo y vuelve a correr la fábrica.',
            )
            self.log(id, 'No se pudo fusionar: la carpeta principal no está limpia o no está en la rama principal')
            return 'espera'
        rotulo, documento = self.documento(id)
        encabezado = re.search(r'^# (.+)$', documento, re.M)
        titulo = re.sub(r'^(Spec|Ficha)\s+', '', encabezado.group(1) if encabezado else '')
        titulo = re.sub(r'^T-\d+\s*[—:-]?\s*', '', titulo)[:100]
        merge = git_seguro(['merge', '--no-ff', '-m', f'{id}: {titulo}' if titulo else id, t['rama']], self.raiz)
        if not merge['ok']:
            git_seguro(['merge', '--abort'], self.raiz)
            self.volver(id, f'{self.principal} cambió y la fusión tiene conflictos. Se repite la integración.')
            self.actualizar(id, estado='spec_lista', motivo=None)
            return 'corregir'
        self.limpiar_carril(t)
        # La ficha del camino rápido no es un contrato: solo las specs quedan en el brain.
        if rotulo == 'Spec':
            self.registrar_spec(id, titulo, t.get('modulos', []))
        self.actualizar(id, estado='fusionada', paso=None, motivo=None, fusionada=ahora())
        self.log(id, f'Fusionada en {self.principal}')
        return 'fusionada'

    def registrar_spec(self, id, titulo, modulos):
        """Guarda la spec fusionada en brain/specs/ como contrato, para que las próximas specs no lo contradigan."""
        dir_specs = os.path.join(self.raiz, 'brain', 'specs')
        escribir_texto(os.path.join(dir_specs, f'{id}.md'), self.almacen.leer_archivo(id, 'spec.md'))
        indice = os.path.join(dir_specs, 'INDICE.md')
        if not os.path.exists(indice):
            escribir_texto(indice, '# Índice de specs fusionadas\n\nFormato: `- [T-xxx — título](T-xxx.md) · módulos: rutas`\n\n')
        linea = f'- [{id} — {titulo or "sin título"}]({id}.md) · módulos: {", ".join(modulos) or "—"}\n'
        escribir_texto(indice, linea, modo='a')
        git(['add', os.path.join('brain', 'specs')], self.raiz)
        git(['commit', '--quiet', '-m', f'docs: contrato de {id} en brain/specs'], self.raiz)

    # ---------- informe ----------

    def estado(self, id=None):
        if id:
            return json.dumps(self.almacen.leer(id), indent=2, ensure_ascii=False)
        tareas = self.almacen.listar()
        if not tareas:
            return 'No hay tareas. Crea una con: python factory/conductor/cli.py nueva "<pedido>"'
        filas = [
            ' | '.join([
                t['id'], t.get('camino') or '—', t['estado'], t.get('paso') or '', str(t['vueltas']), f'US$ {t["costo_usd"]:.2f}',
                ','.join(t['depende_de']) or '—', t.get('motivo') or '',
            ])
            for t in tareas
        ]
        total = sum(t['costo_usd'] for t in tareas)
        return '\n'.join([
            'ID | camino | estado | paso | vueltas | costo | depende de | motivo',
            *filas,
            '',
            f'Costo total: US$ {total:.2f} · hoy: US$ {self.almacen.costo_del_dia():.2f} de {self.cfg["presupuesto_usd_diario"]}',
        ])
