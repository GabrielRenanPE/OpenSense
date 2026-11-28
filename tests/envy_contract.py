#!/usr/bin/env python3
"""Optional contract check against the separately installed, audited Envy source.

Usage: python3 tests/envy_contract.py /path/to/envycontrol.py
No dependency is redistributed. The exact source is loaded only after its hash
matches; filesystem lookups and external operations use temporary fixtures.
"""
import importlib.util
from pathlib import Path
import sys
import types
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('fixtures', Path(__file__).with_name('maintenance_test.py'))
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
m = fixtures.m


def main():
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python3 tests/envy_contract.py /path/to/envycontrol.py')
    source = Path(sys.argv[1]).read_bytes()
    if m.digest(source) != m.ENVY_SHA:
        raise SystemExit('Source hash does not match the audited contract; nothing executed.')
    checks = 0
    for mode, failure in [('integrated', False), ('hybrid', False), ('integrated', True)]:
        case = fixtures.Tests()
        case.setUp()
        try:
            file = case.s.path('/usr/lib/python3.14/site-packages/envycontrol.py')
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(source)
            fixtures.put(case.s, '/etc/modprobe.d/nvidia.conf', 'previous local config')
            class IsolatedModule(types.ModuleType):
                def __setattr__(self, name, value):
                    super().__setattr__(name, value)
                    if name == 'create_file':
                        # Only get_current_mode needs os after the write/cleanup
                        # callbacks are replaced. No actual host lookup allowed.
                        self.__dict__['os'] = types.SimpleNamespace(path=types.SimpleNamespace(
                            exists=lambda p: case.s.path(p).exists()))
            with patch.object(m.importlib.util, 'module_from_spec', lambda s: IsolatedModule(s.name)):
                plan = m.gpu_plan(case.s, mode)
                assert not plan['errors'], plan['errors']
                case.runner.skip_image = failure
                if failure:
                    try:
                        m.gpu_apply(case.s, mode, plan['id'])
                    except m.Refused as e:
                        assert 'Recuperação parcial' in str(e), str(e)
                    else:
                        raise AssertionError('Unchanged generated image was accepted')
                    assert case.s.read('/etc/modprobe.d/nvidia.conf') == 'previous local config'
                else:
                    result = m.gpu_apply(case.s, mode, plan['id'])
                    assert result['state'] == 'complete', result
                    if mode == 'integrated':
                        assert case.s.path('/etc/modprobe.d/blacklist-nvidia.conf').is_file()
                        assert case.s.path('/etc/udev/rules.d/50-remove-nvidia.rules').is_file()
                    else:
                        assert case.s.path('/etc/modprobe.d/nvidia.conf').is_file()
                        assert case.runner.service == 'enabled'
            checks += 1
        finally:
            case.tearDown()
    print(f'EnvyControl 3.5.2 audited source: {checks} isolated scenarios passed (both modes + failed publication).')


if __name__ == '__main__':
    main()
