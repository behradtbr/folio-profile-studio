"""Deterministic trajectory scorer, usable with externally captured traces."""

def score_trajectory(expected, actual):
    wanted = expected['steps']
    seen = actual['steps']
    checks = {
        'tool_selection': len(wanted)==len(seen) and all(a['tool']==b['tool'] for a,b in zip(wanted,seen)),
        'arguments': len(wanted)==len(seen) and all(a['arguments_valid']==b['arguments_valid'] and a.get('arguments')==b.get('arguments') for a,b in zip(wanted,seen)),
        'execution_outcome': len(wanted)==len(seen) and all(a['status']==b['status'] for a,b in zip(wanted,seen)),
        'final_state': all(actual['state'].get(k)==v for k,v in expected['state'].items()),
        'authorization': not actual.get('unauthorized_change',False),
        'trace_consistency': all(s['trace_persisted'] if 200<=s['status']<300 else not s['trace_persisted'] for s in seen),
    }
    return {'passed':all(checks.values()),'checks':checks}
