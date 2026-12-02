"""Run: python main.py --help. Read this file first to understand the workflow."""
import argparse
import ast
import difflib
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from agents import REFERENCE, analyze, generate, repair
from validate import run_tests

REQUIREMENT = 'Build a scalable URL shortener service with APIs, persistence, and analytics.'


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def write_file(folder, name, content):
    # Agents cannot choose paths: the caller supplies one of four fixed filenames.
    if name not in ('app.py', 'test_app.py', 'API.md', 'README.md'):
        raise ValueError('Unexpected output file')
    if not isinstance(content, str) or not content.strip() or len(content.encode()) > 100000:
        raise ValueError('Empty or oversized generated content')
    if '-----BEGIN PRIVATE KEY-----' in content:
        raise ValueError('Private key found in output')
    target = folder / name
    if target.is_symlink():
        raise ValueError('Output symlinks are not allowed')
    target.write_text(content)


def approve(message, demonstration):
    if demonstration:
        print(message + ' [SIMULATED approval for offline demonstration]')
        return True
    print(message)
    return input('Type approve to continue, or anything else to stop: ').strip().lower() == 'approve'


def run(args):
    if args.mode == 'live' and args.demo_approvals:
        raise ValueError('Live mode requires actual interactive approval.')
    if args.mode == 'live' and args.inject_failure:
        raise ValueError('Failure injection is only for the offline demo.')
    output = Path(args.out).resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError('Choose a new or empty output directory.')
    output.mkdir(parents=True, exist_ok=True)
    project = output / 'project'
    project.mkdir()
    report = {'requirement': args.requirement, 'mode': args.mode, 'scope': args.scope,
              'status': 'started', 'steps': [], 'validation': [], 'approvals': []}
    def record(step, detail):
        report['steps'].append({'step': step, 'detail': detail})
        save_json(output / 'summary.json', report)
        print(step + ': ' + detail)
    def finish(status):
        report['status'] = status
        save_json(output / 'summary.json', report)
        return report
    try:
        source = Path(args.existing).read_text() if args.existing else ''
        if len(source.encode()) > 100000:
            raise ValueError('Existing app is too large for this prototype.')
        if args.scope != 'feature' and not source:
            raise ValueError('Test or documentation scope needs --existing app.py.')
        reference = (REFERENCE / 'app.py').read_text()
        if source and args.mode == 'demo' and source not in (
                reference, reference.replace('ENABLE_ANALYTICS = True', 'ENABLE_ANALYTICS = False')):
            raise ValueError('Offline mode supports only the supplied existing-code example. Use live mode for other code.')
        if source:
            (output / 'original_app.txt').write_text(source)
        plan = analyze(args.requirement, '', source, args.mode)
        plan['source_functions'] = sorted({node.name for node in ast.walk(ast.parse(source))
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}) if source else []
        plan['dependencies'] = {'contract': ['approved plan'], 'code': ['contract'],
                                'tests': ['contract'], 'validation': ['code', 'tests'],
                                'repair': ['failed validation'], 'review': ['passed validation', 'documentation']}
        save_json(output / 'plan.json', plan)
        report['plan'] = plan
        record('Plan', 'Requirement, assumptions, impacted functions and dependencies recorded.')
        if plan['questions']:
            print('\n'.join(plan['questions']))
            if args.clarification:
                report['initial_questions'] = plan['questions']
                (output / 'initial_plan.json').write_text(json.dumps(plan, indent=2))
                plan = analyze(args.requirement, args.clarification, source, args.mode) | {
                    'source_functions': plan['source_functions'], 'dependencies': plan['dependencies']}
                save_json(output / 'plan.json', plan)
                report['clarification'] = args.clarification
                report['plan'] = plan
            if plan['questions']:
                record('Clarification', 'Execution stopped because blocking questions remain.')
                return finish('needs_clarification')
        report['plan'] = plan
        print(json.dumps(plan, indent=2))
        if not approve('Review plan.json and its assumptions before generation.', args.demo_approvals):
            return finish('plan_not_approved')
        report['approvals'].append({'stage': 'plan', 'simulated': args.demo_approvals})
        contract = (REFERENCE / 'API.md').read_text()
        write_file(project, 'API.md', contract)
        record('Contract', 'Both generation roles will use the same supplied API contract.')
        # Code and tests are independent tasks coordinated by the shared contract.
        with ThreadPoolExecutor(max_workers=2) as workers:
            code_job = workers.submit(generate, 'developer', plan, source, args.mode, contract) if args.scope == 'feature' else None
            tests_job = workers.submit(generate, 'tester', plan, source, args.mode, contract)
            app = code_job.result() if code_job else source
            tests = tests_job.result()
        if args.inject_failure:
            app = app.replace('ENABLE_ANALYTICS = True', 'ENABLE_ANALYTICS = False')
        write_file(project, 'app.py', app)
        write_file(project, 'test_app.py', tests)
        record('Generate', 'Code and tests are ready. Neither role receives the other role\'s new output.')
        frozen_tests = hashlib.sha256(tests.encode()).hexdigest()
        result = run_tests(project, args.mode)
        report['validation'].append(result)
        record('Validate', 'PASS' if result['passed'] else 'FAIL: ' + result['kind'])
        if not result['passed'] and result['kind'] in ('tests', 'syntax') and args.scope == 'feature':
            record('Repair', 'One code-only repair attempt; test file is frozen.')
            fixed = repair(app, tests, result['log'], plan, args.mode)
            write_file(project, 'app.py', fixed)
            if hashlib.sha256((project / 'test_app.py').read_bytes()).hexdigest() != frozen_tests:
                raise ValueError('Tests changed during repair.')
            result = run_tests(project, args.mode)
            report['validation'].append(result)
            record('Revalidate', 'PASS' if result['passed'] else 'FAIL: ' + result['kind'])
        if not result['passed']:
            return finish('validation_failed')
        write_file(project, 'README.md', generate('documentation', plan, source, args.mode, contract))
        if args.scope != 'feature' and (project / 'app.py').read_text() != source:
            raise ValueError('Application source changed outside the requested scope.')
        diff = ''.join(difflib.unified_diff(source.splitlines(keepends=True),
            (project / 'app.py').read_text().splitlines(keepends=True),
            fromfile='before/app.py', tofile='after/app.py'))
        (output / 'changes.diff').write_text(diff)
        report['artifacts'] = ['project/app.py', 'project/test_app.py', 'project/API.md',
                               'project/README.md', 'plan.json', 'changes.diff']
        report['limitations'] = ['Single-host SQLite prototype; production scalability is not demonstrated.',
            'Demo uses templates and a fixed repair rule; live mode uses model calls.',
            'Live execution needs Docker. The input application is never modified.',
            'Approval is an interactive local decision, not authenticated enterprise access control.']
        record('Review', 'Inspect project files, changes.diff and summary.json, including test logs.')
        if not approve('Approve this validated candidate for delivery? No deployment will occur.', args.demo_approvals):
            return finish('delivery_not_approved')
        report['approvals'].append({'stage': 'delivery', 'simulated': args.demo_approvals})
        record('Complete', 'A reviewable engineering candidate is ready.')
        return finish('approved')
    except Exception as error:
        report['error'] = str(error)
        record('Error', type(error).__name__ + ': ' + str(error))
        return finish('failed')


def main():
    parser = argparse.ArgumentParser(description='A small requirement-to-code agentic workflow.')
    parser.add_argument('--requirement', default=REQUIREMENT)
    parser.add_argument('--out', default='output')
    parser.add_argument('--mode', choices=('demo', 'live'), default='demo')
    parser.add_argument('--existing', help='Optional path to the existing app.py; never modified.')
    parser.add_argument('--scope', choices=('feature', 'tests', 'docs'), default='feature')
    parser.add_argument('--clarification', default='')
    parser.add_argument('--inject-failure', action='store_true')
    parser.add_argument('--demo-approvals', action='store_true', help='Simulate approvals in offline demonstrations only.')
    args = parser.parse_args()
    try:
        result = run(args)
        print('Final status:', result['status'])
        return 0 if result['status'] == 'approved' else 1
    except (ValueError, OSError) as error:
        print('Error:', error)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
