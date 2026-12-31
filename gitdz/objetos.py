"""Objetos do Git: blob, tree e commit.

Todo objeto é `tipo + espaço + tamanho + \\0 + conteúdo`, comprimido com zlib
e nomeado pelo SHA-1 do conteúdo sem compressão. O nome é o endereço: o mesmo
conteúdo sempre produz o mesmo hash, e é por isso que o Git é um grafo
endereçável por conteúdo.
"""

from __future__ import annotations

import hashlib
import os
import zlib
from dataclasses import dataclass
from pathlib import Path

BLOB = "blob"
TREE = "tree"
COMMIT = "commit"

MODO_ARQUIVO = 0o100644
MODO_EXECUTAVEL = 0o100755
MODO_DIRETORIO = 0o40000


@dataclass(frozen=True)
class Objeto:
    tipo: str
    dados: bytes


def _cabecalho(tipo: str, dados: bytes) -> bytes:
    return f"{tipo} {len(dados)}\0".encode()


def calcular_hash(tipo: str, dados: bytes) -> str:
    """SHA-1 do objeto completo, incluindo o cabeçalho."""
    return hashlib.sha1(_cabecalho(tipo, dados) + dados).hexdigest()


def caminho_do_objeto(raiz_git: Path, sha: str) -> Path:
    return raiz_git / "objects" / sha[:2] / sha[2:]


def escrever_objeto(raiz_git: Path, tipo: str, dados: bytes) -> str:
    """Grava o objeto e devolve o SHA. Idempotente: mesmo conteúdo, mesmo arquivo."""
    sha = calcular_hash(tipo, dados)
    destino = caminho_do_objeto(raiz_git, sha)

    if destino.exists():
        return sha

    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_suffix(".tmp")
    temporario.write_bytes(zlib.compress(_cabecalho(tipo, dados) + dados))
    os.replace(temporario, destino)  # troca atômica
    return sha


def ler_objeto(raiz_git: Path, sha: str) -> Objeto:
    caminho = caminho_do_objeto(raiz_git, sha)
    if not caminho.exists():
        raise FileNotFoundError(f"objeto {sha} não existe no repositório")

    bruto = zlib.decompress(caminho.read_bytes())
    tipo, _, resto = bruto.partition(b" ")
    tamanho, _, dados = resto.partition(b"\0")

    if int(tamanho) != len(dados):
        raise ValueError(
            f"objeto {sha} corrompido: cabeçalho diz {int(tamanho)} bytes, "
            f"conteúdo tem {len(dados)}"
        )

    return Objeto(tipo.decode(), dados)


# --- tree ---------------------------------------------------------------

@dataclass(frozen=True)
class EntradaTree:
    modo: int
    nome: str
    sha: str

    @property
    def e_diretorio(self) -> bool:
        return self.modo == MODO_DIRETORIO

    @property
    def modo_texto(self) -> str:
        return f"{self.modo:o}"


def montar_tree(entradas: list[EntradaTree]) -> bytes:
    """Serializa entradas de tree.

    A ordenação é a do Git, não a alfabética comum: diretório é comparado como
    se tivesse uma barra no fim do nome. Sem isso, `foo.txt` e a pasta `foo/`
    saem na ordem errada e o SHA não bate com o do Git.
    """
    def chave(e: EntradaTree) -> bytes:
        nome = e.nome.encode()
        return nome + b"/" if e.e_diretorio else nome

    partes = []
    for e in sorted(entradas, key=chave):
        partes.append(e.modo_texto.encode() + b" " + e.nome.encode() + b"\0")
        partes.append(bytes.fromhex(e.sha))
    return b"".join(partes)


def ler_tree(dados: bytes) -> list[EntradaTree]:
    entradas: list[EntradaTree] = []
    i = 0
    while i < len(dados):
        espaco = dados.index(b" ", i)
        nulo = dados.index(b"\0", espaco)
        modo = int(dados[i:espaco], 8)
        nome = dados[espaco + 1:nulo].decode()
        sha = dados[nulo + 1:nulo + 21].hex()
        entradas.append(EntradaTree(modo, nome, sha))
        i = nulo + 21
    return entradas


# --- commit -------------------------------------------------------------

@dataclass(frozen=True)
class Commit:
    sha: str
    tree: str
    pais: list[str]
    autor: str
    committer: str
    mensagem: str


def montar_commit(tree: str, pais: list[str], autor: str, committer: str, mensagem: str) -> bytes:
    linhas = [f"tree {tree}"]
    linhas += [f"parent {p}" for p in pais]
    linhas += [f"author {autor}", f"committer {committer}", "", mensagem.rstrip("\n")]
    return "\n".join(linhas).encode()


def ler_commit(sha: str, dados: bytes) -> Commit:
    cabeca, _, mensagem = dados.partition(b"\n\n")
    tree = ""
    pais: list[str] = []
    autor = ""
    committer = ""

    for linha in cabeca.decode().splitlines():
        chave, _, valor = linha.partition(" ")
        if chave == "tree":
            tree = valor
        elif chave == "parent":
            pais.append(valor)
        elif chave == "author":
            autor = valor
        elif chave == "committer":
            committer = valor

    return Commit(sha, tree, pais, autor, committer, mensagem.decode())
