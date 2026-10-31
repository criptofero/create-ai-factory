"""Copia la plantilla de la IA Factory a una carpeta nueva y deja el repo git listo.

Uso: uvx --from git+https://github.com/criptofero/create-ai-factory create-ai-factory mi-proyecto
"""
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


def copiar(origen, destino, nombre_proyecto):
    destino.mkdir(parents=True, exist_ok=True)
    for entrada in origen.iterdir():
        if entrada.name in IGNORAR:
            continue
        hacia = destino / RENOMBRAR.get(entrada.name, entrada.name)
        if entrada.is_dir():
            copiar(entrada, hacia, nombre_proyecto)
        elif entrada.suffix in ('.md', '.json'):
            texto = entrada.read_text(encoding='utf-8').replace('{{NOMBRE}}', nombre_proyecto)
            hacia.write_text(texto, encoding='utf-8', newline='\n')
        else:
            shutil.copyfile(entrada, hacia)


def git(args, cwd):
    subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True)


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        flujo.reconfigure(encoding='utf-8', errors='replace')
    args = sys.argv[1:] if argv is None else argv
    sin_git = '--sin-git' in args
    destino = next((a for a in args if not a.startswith('--')), None)

    if not destino:
        destino = input('Nombre de la carpeta del proyecto: ').strip()
    if not destino:
        print('Falta el nombre de la carpeta. Uso: create-ai-factory mi-proyecto', file=sys.stderr)
        return 1

    ruta = Path(destino).resolve()
    if ruta.exists() and any(f.name != '.git' for f in ruta.iterdir()):
        print(f'La carpeta {ruta} no está vacía. Usa una carpeta nueva o vacía.', file=sys.stderr)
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
