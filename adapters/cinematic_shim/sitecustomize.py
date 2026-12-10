"""Python runs this at start-up when this folder is on PYTHONPATH (only the engine's subprocesses).

It patches the vendored engine and caption modules as they are imported; see shaping.py.
"""
import importlib.abc
import importlib.util
import sys

import shaping

_TARGETS = {"engine": shaping.patch_engine, "captions": shaping.patch_captions}


class _PatchOnImport(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        patch = _TARGETS.get(name)
        if patch is None:
            return None
        sys.meta_path.remove(self)
        try:
            spec = importlib.util.find_spec(name)
        finally:
            sys.meta_path.insert(0, self)
        if spec is None or spec.loader is None:
            return spec
        run_module = spec.loader.exec_module

        def exec_module(module):
            run_module(module)
            patch(module)

        spec.loader.exec_module = exec_module
        return spec


sys.meta_path.insert(0, _PatchOnImport())
