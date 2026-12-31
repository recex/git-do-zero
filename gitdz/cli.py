"""Interface de linha de comando."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import objetos as ob
from . import refs
from .repositorio import ErroGit, Repositorio


def _imprimir_status(status: dict) -> None:
    try:
        repo = Repositorio.abrir()
        branch = refs.ler_head(repo.git).removeprefix("refs/heads/")
        print(f"No branch {branch}")
    except ErroGit:
        pass

    if not any(status.values()):
        print("nada para commitar, árvore de trabalho limpa")
        return

    if status["para_commit"]:
        print("\nMudanças a serem commitadas:")
        for acao, caminho in status["para_commit"]:
            print(f"\t{acao}: {caminho}")

    if status["nao_commitado"]:
        print("\nMudanças não commitadas:")
        for acao, caminho in status["nao_commitado"]:
            print(f"\t{acao}: {caminho}")

    if status["nao_rastreados"]:
        print("\nArquivos não rastreados:")
        for _, caminho in status["nao_rastreados"]:
            print(f"\t{caminho}")


def cmd_init(args) -> int:
    repo = Repositorio.init(args.caminho)
    print(f"repositório gitdz criado em {repo.git}")
    return 0


def cmd_add(args) -> int:
    repo = Repositorio.abrir()
    adicionados = repo.adicionar(args.caminhos)
    for caminho in adicionados:
        print(f"adicionado: {caminho}")
    return 0


def cmd_commit(args) -> int:
    repo = Repositorio.abrir()
    sha = repo.commit(args.mensagem)
    branch = refs.ler_head(repo.git).removeprefix("refs/heads/")
    print(f"[{branch} {sha[:7]}] {args.mensagem.splitlines()[0]}")
    return 0


def cmd_status(args) -> int:
    repo = Repositorio.abrir()
    _imprimir_status(repo.status())
    return 0


def cmd_log(args) -> int:
    repo = Repositorio.abrir()
    historico = repo.historico()
    if not historico:
        print("nenhum commit ainda")
        return 0

    for commit in historico:
        if args.oneline:
            print(f"{commit.sha[:7]} {commit.mensagem.splitlines()[0]}")
        else:
            print(f"commit {commit.sha}")
            print(f"Autor: {commit.autor}")
            print(f"\n    {commit.mensagem.splitlines()[0]}\n")
    return 0


def cmd_ls_tree(args) -> int:
    repo = Repositorio.abrir()
    for modo, tipo, caminho in repo.ls_tree(args.ref):
        print(f"{modo} {tipo} {ob.calcular_hash(ob.BLOB, b'')[:7]}\t{caminho}")
    return 0


def cmd_cat_file(args) -> int:
    repo = Repositorio.abrir()
    obj = ob.ler_objeto(repo.git, args.sha)
    print(f"tipo: {obj.tipo}")
    print(f"tamanho: {len(obj.dados)}")
    print(obj.dados.decode(errors="replace"))
    return 0


def cmd_hash_object(args) -> int:
    repo = Repositorio.abrir()
    print(repo.hash_arquivo(Path(args.arquivo)))
    return 0


def cmd_branch(args) -> int:
    repo = Repositorio.abrir()
    if args.nome:
        repo.criar_branch(args.nome)
        return 0

    atual = refs.ler_head(repo.git).removeprefix("refs/heads/")
    for nome in refs.listar_branches(repo.git):
        marcador = "*" if nome == atual else " "
        print(f"{marcador} {nome}")
    return 0


def cmd_checkout(args) -> int:
    repo = Repositorio.abrir()
    repo.checkout(args.nome)
    print(f"alternado para {args.nome}")
    return 0


def cmd_diff(args) -> int:
    repo = Repositorio.abrir()
    saida = repo.diff()
    if saida:
        print(saida, end="")
    return 0


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gitdz",
        description="Um Git implementado do zero. O git de verdade lê o que ele escreve.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    p = sub.add_parser("init", help="cria um repositório")
    p.add_argument("caminho", nargs="?", default=".")
    p.set_defaults(funcao=cmd_init)

    p = sub.add_parser("add", help="adiciona arquivos ao index")
    p.add_argument("caminhos", nargs="+")
    p.set_defaults(funcao=cmd_add)

    p = sub.add_parser("commit", help="grava um commit")
    p.add_argument("-m", "--mensagem", required=True)
    p.set_defaults(funcao=cmd_commit)

    p = sub.add_parser("status", help="mostra o estado da árvore")
    p.set_defaults(funcao=cmd_status)

    p = sub.add_parser("log", help="lista o histórico")
    p.add_argument("--oneline", action="store_true")
    p.set_defaults(funcao=cmd_log)

    p = sub.add_parser("ls-tree", help="lista os arquivos de um commit")
    p.add_argument("ref", nargs="?", default="HEAD")
    p.set_defaults(funcao=cmd_ls_tree)

    p = sub.add_parser("cat-file", help="mostra um objeto")
    p.add_argument("sha")
    p.set_defaults(funcao=cmd_cat_file)

    p = sub.add_parser("hash-object", help="calcula o hash de um arquivo")
    p.add_argument("arquivo")
    p.set_defaults(funcao=cmd_hash_object)

    p = sub.add_parser("branch", help="lista ou cria branch")
    p.add_argument("nome", nargs="?")
    p.set_defaults(funcao=cmd_branch)

    p = sub.add_parser("checkout", help="troca de branch")
    p.add_argument("nome")
    p.set_defaults(funcao=cmd_checkout)

    p = sub.add_parser("diff", help="diferença entre index e árvore de trabalho")
    p.set_defaults(funcao=cmd_diff)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    try:
        return args.funcao(args)
    except ErroGit as e:
        print(f"gitdz: {e}", file=sys.stderr)
        return 1
    except FileNotFoundError as e:
        print(f"gitdz: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
