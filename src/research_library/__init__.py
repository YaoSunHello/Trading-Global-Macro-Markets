"""Stable, versioned references to existing implementations; no duplicate formulas."""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
from importlib import import_module, metadata
import inspect
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "research/components.yaml"


def search_components(query="", *, registry=REGISTRY):
    entries = yaml.safe_load(Path(registry).read_text())["components"]
    identities = [(entry["name"], entry["version"]) for entry in entries]
    if len(identities) != len(set(identities)):
        raise ValueError("Duplicate component name/version in registry")
    return [
        deepcopy(entry) for entry in entries
        if query.casefold() in json.dumps(entry, sort_keys=True).casefold()
    ]


@dataclass(frozen=True)
class Component:
    record: dict
    parameters: dict
    implementation: object

    def __call__(self, **inputs):
        if set(inputs) & set(self.parameters):
            raise ValueError("Pass configured parameters to resolve_component, not as data inputs")
        return self.implementation(**inputs, **self.parameters)

    def provenance(self):
        source = Path(inspect.getsourcefile(self.implementation))
        dependencies = {}
        for package in self.record["dependencies"]:
            try:
                dependencies[package] = metadata.version(package)
            except metadata.PackageNotFoundError:
                dependencies[package] = "not installed"
        return {
            "name": self.record["name"], "version": self.record["version"],
            "parameters": deepcopy(self.parameters), "entrypoint": self.record["entrypoint"],
            "implementation_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "definition_files": {
                name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                for name in self.record.get("definition_files", [])
            },
            "dependencies": dependencies,
        }


def resolve_component(name, version, parameters=None, *, registry=REGISTRY):
    matches = [
        entry for entry in search_components(registry=registry)
        if entry["name"] == name and entry["version"] == version
    ]
    if len(matches) != 1:
        raise KeyError(f"No registered component {name}@{version}; no version fallback")
    record = matches[0]
    defaults = record["parameters"]
    parameters = deepcopy({} if parameters is None else parameters)
    if not isinstance(parameters, dict) or set(parameters) - set(defaults):
        raise ValueError(f"Unsupported parameters for {name}: {parameters}")
    configured = {**deepcopy(defaults), **parameters}
    json.dumps(configured, allow_nan=False)
    module, attribute = record["entrypoint"].split(":")
    implementation = getattr(import_module(module), attribute)
    inspect.signature(implementation).bind_partial(**configured)
    return Component(record, configured, implementation)
