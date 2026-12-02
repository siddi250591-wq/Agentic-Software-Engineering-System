"""Each function is one agent role. Python owns permissions; models only propose text."""
from pathlib import Path
from model import ask_model

REFERENCE = Path(__file__).parent / 'reference'


def analyze(requirement, clarification, source, mode):
    if mode == 'live':
        plan = ask_model('planning agent',
            'Return {problem:string, questions:[string], assumptions:[string], architecture:string, '
            'impacted_code:[string], tasks:[string], risks:[string]}. '
            'Target a small Python standard-library URL shortener. Ask blocking questions for '
            'unsupported or unclear scope. Clearly distinguish local functionality from future scaling. '
            'Existing source is app.py; identify relevant functions and data flow when present.',
            {'requirement': requirement, 'clarification': clarification, 'existing_app': source})
        for name in ('questions', 'assumptions', 'impacted_code', 'tasks', 'risks'):
            if not isinstance(plan.get(name), list) or not all(isinstance(x, str) for x in plan[name]):
                raise ValueError('Invalid planning response: ' + name)
        for name in ('problem', 'architecture'):
            if not isinstance(plan.get(name), str):
                raise ValueError('Invalid planning response: ' + name)
        return plan
    text = (requirement + ' ' + clarification).lower()
    # This is an explicit offline profile, not general natural-language understanding.
    supported = 'url' in text and any(word in text for word in ('shorten', 'short link'))
    unclear = not supported or ('better' in requirement.lower() and not clarification)
    extensions = any(word in requirement.lower() for word in ('expiry', 'expiration', 'oauth', 'geolocation', 'redis'))
    if extensions and 'reference' not in clarification.lower():
        unclear = True
    return {
        'problem': requirement + (' Clarification: ' + clarification if clarification else ''),
        'questions': ['Should we build the reference URL shortener with persistent links and total click counts? '
                      'Offline mode does not implement additional features.'] if unclear else [],
        'assumptions': ['SQLite is sufficient for a local prototype.',
                        'Analytics means total successful resolution requests, not unique visitors.',
                        'Authentication, expiry and public deployment are outside this prototype.'],
        'architecture': 'HTTP handler -> Store -> SQLite. For future scale, use stateless API '
                        'instances, shared storage, a cache and asynchronous analytics.',
        'impacted_code': ['Handler.do_GET exposes statistics; Store.stats reads existing click counts; '
                          'Store.resolve must continue to redirect and count requests.'] if source else [],
        'tasks': ['Agree the API contract.', 'Generate application code and tests from that contract.',
                  'Run validation; repair code once if tests fail.', 'Write documentation and review the result.'],
        'risks': ['SQLite serializes writes and limits throughput.',
                  'Public redirects need abuse controls and rate limiting.',
                  'Generated tests can miss mistakes; human review is still necessary.']}


def generate(role, plan, source, mode, contract):
    names = {'developer': 'app.py', 'tester': 'test_app.py', 'documentation': 'README.md'}
    if mode == 'live':
        instruction = ('Return {content:string} containing the complete ' + names[role] + '. '
            'Use Python 3.11 standard library only. Follow the API and Python interfaces exactly. '
            'Tests must use unittest, temporary SQLite files and a real localhost HTTP server; '
            'include at least seven tests. Do not access the external network, environment, or subprocesses. '
            'Documentation must not claim deployed scalability or tests that have not run.')
        result = ask_model(role + ' agent', instruction,
            {'plan': plan, 'api_contract': contract, 'existing_app': source})
        return result.get('content')
    if role == 'developer':
        return (REFERENCE / 'app.py').read_text()
    if role == 'tester':
        return (REFERENCE / 'test_app.py').read_text()
    return ('# Generated URL shortener\n\nRun `python app.py --port 8080 --db links.db`.\n'
            'Run `python -m unittest discover -v`. See API.md for requests and responses.\n\n'
            'SQLite stores link mappings and click counts. Opening a short link returns HTTP 302.\n'
            'Each successful resolution increments its count, including bots and retries.\n\n'
            'This is a single-host prototype. Production work includes authentication for creation and '
            'statistics, a TLS gateway, abuse controls, rate limits, backups, monitoring and HA. '
            'SQLite is not a horizontally scalable database. A future design could use PostgreSQL '
            'or a partitioned store, caching and durable asynchronous click processing. '
            'That design must address event loss, duplicates and analytics delay. No throughput '
            'or availability claim has been measured.\n')


def repair(app, tests, failure, plan, mode):
    if mode == 'demo':
        if 'ENABLE_ANALYTICS = False' not in app:
            raise ValueError('The demo has no repair rule for this failure.')
        return app.replace('ENABLE_ANALYTICS = False', 'ENABLE_ANALYTICS = True')
    return ask_model('repair agent',
        'Return {content:string} containing corrected app.py only. Fix the failure against the '
        'unchanged tests and API. Do not weaken or change tests. Use standard-library Python only.',
        {'app': app, 'tests': tests, 'failure': failure, 'plan': plan,
         'api_contract': (REFERENCE / 'API.md').read_text()}).get('content')
