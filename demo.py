"""Create example evidence. Simulation of approval is explicit, offline and labeled."""
import argparse
import contextlib
import io
import json
import shutil
import tempfile
from pathlib import Path
from main import REQUIREMENT, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--approve-demo', action='store_true')
    parser.add_argument('--out', default='demo_results')
    args = parser.parse_args()
    if not args.approve_demo:
        raise SystemExit('This is a demonstration. Pass --approve-demo to simulate its approvals.')
    destination = Path(args.out)
    if destination.exists() and any(destination.iterdir()):
        raise SystemExit('Choose an empty results directory.')
    destination.mkdir(parents=True, exist_ok=True)
    examples = [
        ('greenfield', REQUIREMENT, None, '', False),
        ('brownfield', 'Add a statistics API to the existing URL shortener without changing redirects.',
         str(Path(__file__).parent/'examples/existing_app.py'), '', False),
        ('ambiguous_blocked', 'Make our URL system better.', None, '', False),
        ('ambiguous_clarified', 'Make our URL system better.', None,
         'Build the reference URL shortener with SQLite persistence and total click analytics.', False),
        ('recovery', REQUIREMENT, None, '', True)]
    with tempfile.TemporaryDirectory() as temporary:
        for name, requirement, existing, answer, inject in examples:
            folder = Path(temporary)/name
            options = argparse.Namespace(requirement=requirement, existing=existing, clarification=answer,
                inject_failure=inject, out=str(folder), mode='demo', scope='feature', demo_approvals=True)
            with contextlib.redirect_stdout(io.StringIO()):
                report = run(options)
            expected = 'needs_clarification' if name == 'ambiguous_blocked' else 'approved'
            if report['status'] != expected:
                raise RuntimeError(name + ' failed: ' + str(report.get('error', report['status'])))
            (destination/(name+'.json')).write_text(json.dumps(report, indent=2)+'\n')
            if name == 'greenfield':
                shutil.copytree(folder/'project', destination/'sample_project')
            if name == 'brownfield':
                shutil.copy2(folder/'changes.diff', destination/'brownfield.diff')
            print(name + ': ' + report['status'])
    print('Reports contain actual test logs. Approvals in these examples are simulated.')


if __name__ == '__main__':
    main()
