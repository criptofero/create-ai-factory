"""Copia la plantilla de la IA Factory a una carpeta nueva y deja el repo git listo.

Uso: uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory mi-proyecto
     uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory --existente ruta/al/proyecto
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Instalado, la plantilla viaja dentro del paquete; en el repo vive en ../template.
_AQUI = Path(__file__).resolve().parent
PLANTILLA = next(p for p in (_AQUI / 'template', _AQUI.parent / 'template') if p.is_dir())
# Algunas herramientas de empaquetado ignoran los .gitignore, por eso en la plantilla se llama "gitignore".
RENOMBRAR = {'gitignore': '.gitignore'}
IGNORAR = {'__pycache__'}


INICIO_BLOQUE = '<!-- IA Factory: inicio -->'
FIN_BLOQUE = '<!-- IA Factory: fin -->'


def leer_plantilla(entrada, nombre_proyecto):
    """Lee un archivo de texto de la plantilla con el nombre del proyecto ya puesto."""
    return entrada.read_text(encoding='utf-8').replace('{{NOMBRE}}', nombre_proyecto)


def copiar(origen, destino, nombre_proyecto, existente=False, informe=None):
    """Copia la plantilla. En un proyecto existente nunca sobrescribe: fusiona CLAUDE.md, .gitignore y
    .claude/settings.json, y anota en el informe cualquier otro archivo que ya existía."""
    informe = informe if informe is not None else {'fusionados': [], 'omitidos': []}
    destino.mkdir(parents=True, exist_ok=True)
    for entrada in origen.iterdir():
        if entrada.name in IGNORAR:
            continue
        hacia = destino / RENOMBRAR.get(entrada.name, entrada.name)
        if entrada.is_dir():
            copiar(entrada, hacia, nombre_proyecto, existente, informe)
        elif existente and hacia.exists():
            if fusionar(entrada, hacia, nombre_proyecto):
                informe['fusionados'].append(hacia)
            else:
                informe['omitidos'].append(hacia)
        elif entrada.suffix in ('.md', '.json'):
            hacia.write_text(leer_plantilla(entrada, nombre_proyecto), encoding='utf-8', newline='\n')
        else:
            shutil.copyfile(entrada, hacia)
    return informe


def fusionar(entrada, hacia, nombre_proyecto):
    """Mezcla un archivo de la plantilla con uno que el proyecto ya tiene. Devuelve False si no sabe mezclarlo."""
    actual = hacia.read_text(encoding='utf-8')
    if hacia.name == 'CLAUDE.md':
        if INICIO_BLOQUE not in actual:
            bloque = f'\n\n{INICIO_BLOQUE}\n{leer_plantilla(entrada, nombre_proyecto).strip()}\n{FIN_BLOQUE}\n'
            hacia.write_text(actual.rstrip() + bloque, encoding='utf-8', newline='\n')
        return True
    if hacia.name == '.gitignore':
        faltan = [l for l in leer_plantilla(entrada, nombre_proyecto).splitlines() if l.strip() and l not in actual.splitlines()]
        if faltan:
            hacia.write_text(actual.rstrip() + '\n\n' + '\n'.join(faltan) + '\n', encoding='utf-8', newline='\n')
        return True
    if hacia.name == 'settings.json' and hacia.parent.name == '.claude':
        try:
            dato = json.loads(actual)
        except ValueError:
            return False
        nuevo = json.loads(leer_plantilla(entrada, nombre_proyecto))
        permisos = dato.setdefault('permissions', {})
        for clave, reglas in nuevo['permissions'].items():
            permisos[clave] = list(dict.fromkeys([*permisos.get(clave, []), *reglas]))
        hacia.write_text(json.dumps(dato, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
        return True
    return False


def git(args, cwd):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def acoplar(ruta):
    """Acopla la fábrica a un proyecto que ya existe, en la rama factory/acople, sin sobrescribir nada."""
    if not (ruta / '.git').exists():
        print(f'{ruta} no es un repositorio git. La fábrica trabaja con ramas: ejecuta git init y haz un commit primero.', file=sys.stderr)
        return 1
    if (ruta / 'factory' / 'config.json').exists():
        print(f'{ruta} ya tiene la IA Factory.', file=sys.stderr)
        return 1
    try:
        if git(['status', '--porcelain'], ruta):
            print('Hay cambios sin commit. Haz commit o guárdalos antes de acoplar la fábrica.', file=sys.stderr)
            return 1
        git(['checkout', '-b', 'factory/acople'], ruta)
    except (subprocess.CalledProcessError, OSError) as e:
        print(f'No se pudo preparar la rama factory/acople: {getattr(e, "stderr", "") or e}', file=sys.stderr)
        return 1

    informe = copiar(PLANTILLA, ruta, ruta.name, existente=True)
    print(f'\n✔ IA Factory acoplada en {ruta}, rama factory/acople')
    for f in informe['fusionados']:
        print(f'  · fusionado con lo que ya tenías: {f.relative_to(ruta)}')
    for f in informe['omitidos']:
        print(f'  ⚠ ya existía y no se tocó: {f.relative_to(ruta)} (revísalo a mano)')
    try:
        git(['add', '-A'], ruta)
        git(['commit', '-m', 'chore: acoplar IA Factory'], ruta)
        print('✔ Commit "chore: acoplar IA Factory" en la rama factory/acople')
    except (subprocess.CalledProcessError, OSError):
        print('⚠ No se pudo crear el commit (¿git sin user.name/user.email?). Hazlo a mano.')
    print("""
Siguientes pasos:
  1. Revisa la rama factory/acople y fusiónala en tu rama principal cuando estés conforme.
  2. Abre una sesión de Claude Code y ejecuta /iniciar-proyecto: el arquitecto detecta que ya hay código,
     lee tu stack, arquitectura y carpetas, y te pregunta solo lo que falte.
  3. Después: python factory/conductor/cli.py nueva "<pedido>" o plan --archivo <tu-plan.md>
""")
    return 0


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:] if argv is None else argv
    sin_git = '--sin-git' in args
    existente = '--existente' in args
    destino = next((a for a in args if not a.startswith('--')), None)

    if not destino:
        destino = input('Nombre de la carpeta del proyecto: ').strip()
    if not destino:
        print('Falta el nombre de la carpeta. Uso: create-ai-factory mi-proyecto  (o --existente <carpeta>)', file=sys.stderr)
        return 1

    ruta = Path(destino).resolve()
    if existente:
        return acoplar(ruta)
    if ruta.exists() and any(f.name != '.git' for f in ruta.iterdir()):
        if sys.stdin.isatty() and input(f'{ruta} ya tiene archivos. ¿Acoplar la fábrica a este proyecto existente? [s/N] ').strip().lower() == 's':
            return acoplar(ruta)
        print(f'La carpeta {ruta} no está vacía. Para un proyecto que ya existe usa: create-ai-factory --existente {destino}', file=sys.stderr)
        return 1

    copiar(PLANTILLA, ruta, ruta.name)
    print(f'\n✔ IA Factory copiada en {ruta}')

    if not sin_git:
        try:
            if not (ruta / '.git').exists():
                git(['init', '-b', 'main'], ruta)
            git(['add', '-A'], ruta)
            git(['commit', '-m', 'chore: base de la IA Factory'], ruta)
            print('✔ Repositorio git creado en la rama main con el primer commit')
        except (subprocess.CalledProcessError, OSError):
            print('⚠ No se pudo crear el commit inicial (¿git sin user.name/user.email?).')
            print('  Hazlo a mano antes de usar el conductor: git add -A && git commit -m "base"')

    print(f"""
Siguientes pasos:
  1. cd {destino}
  2. Abre la carpeta en VS Code y una sesión de Claude Code.
  3. Ejecuta /iniciar-proyecto para definir el stack con el agente arquitecto.
  4. Ejecuta /planificar-mvp y luego: python factory/conductor/cli.py correr
""")
    return 0
