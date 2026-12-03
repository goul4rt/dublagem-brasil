"""Lê `schema/datapackage.yaml`, a fonte única de nome, tipo e obrigatoriedade das colunas."""
import pathlib

import pyarrow as pa
import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
ARQUIVO = RAIZ / "schema" / "datapackage.yaml"
TIPO_ARROW = {"string": "string", "integer": "int64"}
TIPO_SQL = {"string": "TEXT", "integer": "INTEGER"}
_ARROW = {"string": pa.string(), "integer": pa.int64()}


def pacote(caminho=ARQUIVO):
    return yaml.safe_load(pathlib.Path(caminho).read_text())


def carregar(caminho=ARQUIVO):
    """{tabela: [campo, ...]} na ordem do dicionário; cada campo traz name, type, description..."""
    return {r["name"]: r["schema"]["fields"] for r in pacote(caminho)["resources"]}


def schema_arrow(campos):
    return pa.schema([pa.field(f["name"], _ARROW[f["type"]], nullable=not f.get("required")) for f in campos])
