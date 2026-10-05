import copy
import importlib.util
import shutil
import tempfile
from pathlib import Path
import unittest
from flyflash.oracle import Oracle
from flyflash.util import digest,write_json,read_json

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('relocate',ROOT/'scripts/Relocate-Run.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class PortableRun(unittest.TestCase):
    def setup_run(self,folder):
        oracle=Oracle('flyflash.fixture_oracle:create')
        schema=copy.deepcopy(oracle.schema);old=copy.deepcopy(oracle.identity)
        old['source_file']='D:/previous/fly/fixture_oracle.py'
        write_json(folder/'config.json',{'oracle':oracle.specification})
        write_json(folder/'oracle_schema.json',schema)
        write_json(folder/'manifest.json',dict(config={'oracle':oracle.specification},oracle=old,code_version='0.1.0',
            experiment_code_sha256={p.name:digest(p) for p in (ROOT/'flyflash').glob('*.py')}))

    def test_paths_only_relocation_with_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.setup_run(root)
            self.assertTrue(module.relocate(root)['changed'])
            self.assertFalse(module.relocate(root)['changed'])
            self.assertEqual(len(list((root/'relocation_history').glob('*_manifest.json'))),1)

    def test_changed_physics_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.setup_run(root)
            s=read_json(root/'oracle_schema.json');s['metrics']['pgm']['scale']=5;write_json(root/'oracle_schema.json',s)
            with self.assertRaisesRegex(RuntimeError,'schema/conditions changed'):module.relocate(root)
            self.assertFalse((root/'relocation_history').exists())
