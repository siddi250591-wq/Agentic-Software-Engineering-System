"""A fixed test command. Unknown/model-generated code always requires Docker."""
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from pathlib import Path


def run_tests(project, mode):
    project = Path(project).resolve()
    try:
        for name in ('app.py', 'test_app.py'):
            ast.parse((project / name).read_text())
    except (SyntaxError, OSError) as error:
        return {'passed': False, 'kind': 'syntax', 'log': str(error)}
    environment = {k: os.environ[k] for k in ('PATH', 'SYSTEMROOT', 'WINDIR', 'DOCKER_HOST') if k in os.environ}
    environment['PYTHONDONTWRITEBYTECODE'] = '1'
    container = 'assignment-' + uuid.uuid4().hex
    if mode == 'live':
        if not shutil.which('docker'):
            return {'passed': False, 'kind': 'setup', 'log': 'Install Docker and pull python:3.11-slim first.'}
        command = ['docker', 'run', '--rm', '--name', container, '--pull=never', '--network=none',
                   '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges',
                   '--memory=256m', '--cpus=1', '--pids-limit=64', '--user=65534:65534',
                   '--tmpfs=/tmp:rw,noexec,nosuid,size=64m', '-e', 'PYTHONDONTWRITEBYTECODE=1',
                   '-v', str(project) + ':/work:ro', '-w', '/work', 'python:3.11-slim',
                   'python', '-B', '-m', 'unittest', 'discover', '-v']
    else:
        command = [sys.executable, '-B', '-m', 'unittest', 'discover', '-v']
    try:
        # Run a copy, keeping database/temp files out of the review candidate.
        with tempfile.TemporaryDirectory() as tmp:
            working = Path(tmp) / 'project'
            shutil.copytree(project, working)
            if mode == 'live':
                command[command.index('-v') + 1] = str(working) + ':/work:ro'
            process = subprocess.Popen(command, cwd=working, env=environment,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = bytearray()
            def read_output():
                for block in iter(lambda: process.stdout.read(4096), b''):
                    output.extend(block[:max(0, 30000 - len(output))])
            reader = threading.Thread(target=read_output, daemon=True)
            reader.start()
            try:
                code = process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                return {'passed': False, 'kind': 'timeout', 'log': 'Tests exceeded 30 seconds.'}
            finally:
                if mode == 'live':
                    try:
                        subprocess.run(['docker', 'rm', '-f', container], env=environment,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                reader.join(timeout=5)
                if not reader.is_alive():
                    process.stdout.close()
            log = output.decode(errors='replace')
        count = re.search(r'Ran (\d+) tests?', log)
        number = int(count[1]) if count else 0
        return {'passed': code == 0 and number >= 7, 'kind': 'tests' if count else 'setup',
                'tests_run': number, 'log': log}
    except OSError as error:
        return {'passed': False, 'kind': 'setup', 'log': str(error)}
