"""As operações do repositório, montadas sobre objetos, index e refs."""

from __future__ import annotations

import difflib
import os
import time
from pathlib import Path

from . import objetos as ob
from . import refs
from .indice import EntradaIndice, Indice

IDENTIDADE_PADRAO = "gitdz <gitdz@local>"


class ErroGit(Exception):
    """Erro de uso ou de estado do repositório."""


def _identidade() -> str:
    nome = os.environ.get("GITDZ_AUTOR", IDENTIDADE_PADRAO)
    fuso = time.strftime("%z") or "+0000"
    return f"{nome} {int(time.time())} {fuso}"


class Repositorio:
    def __init__(self, raiz: Path, git: Path) -> None:
        self.raiz = raiz
        self.git = git

    # --- ciclo de vida --------------------------------------------------

    @classmethod
    def init(cls, caminho: Path | str = ".") -> "Repositorio":
        raiz = Path(caminho).resolve()
        git = raiz / ".git"

        if git.exists():
            raise ErroGit(f"já existe um repositório em {raiz}")

        for pasta in ("objects", "refs/heads"):
            (git / pasta).mkdir(parents=True, exist_ok=True)

        (git / refs.HEAD).write_text("ref: refs/heads/main\n")
        (git / "config").write_text(
            "[core]\n\trepositoryformatversion = 0\n\tbare = false\n"
        )
        return cls(raiz, git)

    @classmethod
    def abrir(cls, caminho: Path | str = ".") -> "Repositorio":
        atual = Path(caminho).resolve()
        for pasta in (atual, *atual.parents):
            if (pasta / ".git").is_dir():
                return cls(pasta, pasta / ".git")
        raise ErroGit("não é um repositório gitdz (ou nenhum diretório pai tem .git)")

    # --- index ----------------------------------------------------------

    @property
    def caminho_indice(self) -> Path:
        return self.git / "index"

    def carregar_indice(self) -> Indice:
        return Indice.ler(self.caminho_indice)

    # --- objetos --------------------------------------------------------

    def hash_arquivo(self, caminho: Path) -> str:
        return ob.calcular_hash(ob.BLOB, caminho.read_bytes())

    def gravar_blob(self, caminho: Path) -> str:
        return ob.escrever_objeto(self.git, ob.BLOB, caminho.read_bytes())

    # --- add ------------------------------------------------------------

    def adicionar(self, caminhos: list[str]) -> list[str]:
        """Adiciona arquivos ao index. Devolve a lista do que entrou."""
        indice = self.carregar_indice()
        adicionados: list[str] = []

        for alvo in caminhos:
            base = (self.raiz / alvo).resolve()
            if not base.exists():
                raise ErroGit(f"caminho não existe: {alvo}")

            arquivos = (
                [base] if base.is_file()
                else sorted(p for p in base.rglob("*") if p.is_file())
            )

            for arquivo in arquivos:
                if ".git" in arquivo.relative_to(self.raiz).parts:
                    continue
                relativo = str(arquivo.relative_to(self.raiz))
                sha = self.gravar_blob(arquivo)
                indice.entradas[relativo] = EntradaIndice.da_worktree(
                    self.raiz, relativo, sha
                )
                adicionados.append(relativo)

        indice.gravar(self.caminho_indice)
        return adicionados

    # --- tree -----------------------------------------------------------

    def _tree_do_indice(self) -> str:
        indice = self.carregar_indice()
        if not indice.entradas:
            raise ErroGit("nada para commitar: o index está vazio")

        arvore: dict = {}
        for entrada in indice.entradas.values():
            partes = entrada.caminho.split("/")
            no = arvore
            for parte in partes[:-1]:
                no = no.setdefault(parte, {})
            no[partes[-1]] = entrada

        def escrever(no: dict) -> str:
            entradas: list[ob.EntradaTree] = []
            for nome, valor in no.items():
                if isinstance(valor, dict):
                    entradas.append(
                        ob.EntradaTree(ob.MODO_DIRETORIO, nome, escrever(valor))
                    )
                else:
                    entradas.append(ob.EntradaTree(valor.modo, nome, valor.sha))
            return ob.escrever_objeto(self.git, ob.TREE, ob.montar_tree(entradas))

        return escrever(arvore)

    def _achatar_tree(self, sha: str, prefixo: str = "") -> dict[str, str]:
        resultado: dict[str, str] = {}
        for entrada in ob.ler_tree(ob.ler_objeto(self.git, sha).dados):
            caminho = prefixo + entrada.nome
            if entrada.e_diretorio:
                resultado.update(self._achatar_tree(entrada.sha, caminho + "/"))
            else:
                resultado[caminho] = entrada.sha
        return resultado

    # --- commit ---------------------------------------------------------

    def commit(self, mensagem: str) -> str:
        tree = self._tree_do_indice()
        ref = refs.ler_head(self.git)
        pai = refs.ler_ref(self.git, ref)

        identidade = _identidade()
        dados = ob.montar_commit(
            tree=tree,
            pais=[pai] if pai else [],
            autor=identidade,
            committer=identidade,
            mensagem=mensagem,
        )
        sha = ob.escrever_objeto(self.git, ob.COMMIT, dados)
        refs.gravar_ref(self.git, ref, sha)
        return sha

    # --- leitura --------------------------------------------------------

    def commit_atual(self) -> str | None:
        return refs.ler_ref(self.git, refs.ler_head(self.git))

    def historico(self) -> list[ob.Commit]:
        sha = self.commit_atual()
        vistos: list[ob.Commit] = []
        while sha:
            commit = ob.ler_commit(sha, ob.ler_objeto(self.git, sha).dados)
            vistos.append(commit)
            sha = commit.pais[0] if commit.pais else None
        return vistos

    def _listar_tree(self, sha: str, prefixo: str = "") -> list[tuple[str, str]]:
        """Lista recursivamente no formato (modo, caminho) do `git ls-tree -r`."""
        linhas: list[tuple[str, str]] = []
        for entrada in ob.ler_tree(ob.ler_objeto(self.git, sha).dados):
            caminho = prefixo + entrada.nome
            if entrada.e_diretorio:
                linhas.extend(self._listar_tree(entrada.sha, caminho + "/"))
            else:
                linhas.append((entrada.modo_texto, caminho))
        return linhas

    def ls_tree(self, ref: str) -> list[tuple[str, str, str]]:
        sha = refs.resolver(self.git, ref)
        if not sha:
            raise ErroGit(f"referência não encontrada: {ref}")
        commit = ob.ler_commit(sha, ob.ler_objeto(self.git, sha).dados)
        return [
            (modo, ob.BLOB, caminho)
            for modo, caminho in sorted(self._listar_tree(commit.tree), key=lambda x: x[1])
        ]

    # --- status ---------------------------------------------------------

    def status(self) -> dict[str, list[tuple[str, str]]]:
        indice = self.carregar_indice().entradas
        head_sha = self.commit_atual()

        tree_head: dict[str, str] = {}
        if head_sha:
            commit = ob.ler_commit(head_sha, ob.ler_objeto(self.git, head_sha).dados)
            tree_head = self._achatar_tree(commit.tree)

        worktree = {
            str(p.relative_to(self.raiz)): p
            for p in self.raiz.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(self.raiz).parts
        }

        para_commit: list[tuple[str, str]] = []
        for caminho in sorted(set(tree_head) | set(indice)):
            antes = tree_head.get(caminho)
            depois = indice[caminho].sha if caminho in indice else None
            if antes == depois:
                continue
            if antes is None:
                para_commit.append(("novo", caminho))
            elif depois is None:
                para_commit.append(("removido", caminho))
            else:
                para_commit.append(("modificado", caminho))

        nao_commitado: list[tuple[str, str]] = []
        for caminho, entrada in sorted(indice.items()):
            if caminho not in worktree:
                nao_commitado.append(("removido", caminho))
            elif self.hash_arquivo(worktree[caminho]) != entrada.sha:
                nao_commitado.append(("modificado", caminho))

        nao_rastreados = sorted(set(worktree) - set(indice))

        return {
            "para_commit": para_commit,
            "nao_commitado": nao_commitado,
            "nao_rastreados": [(("novo"), c) for c in nao_rastreados],
        }

    # --- diff -----------------------------------------------------------

    def diff(self) -> str:
        """Diferença entre o index e a árvore de trabalho, em formato unified."""
        indice = self.carregar_indice().entradas
        saida: list[str] = []

        for caminho, entrada in sorted(indice.items()):
            arquivo = self.raiz / caminho
            if not arquivo.is_file():
                continue

            atual = arquivo.read_bytes()
            if ob.calcular_hash(ob.BLOB, atual) == entrada.sha:
                continue

            antigo = ob.ler_objeto(self.git, entrada.sha).dados
            try:
                a = antigo.decode().splitlines(keepends=True)
                b = atual.decode().splitlines(keepends=True)
            except UnicodeDecodeError:
                saida.append(f"Binário: {caminho} mudou\n")
                continue

            saida.extend(
                difflib.unified_diff(a, b, fromfile=f"a/{caminho}", tofile=f"b/{caminho}")
            )

        return "".join(saida)

    # --- branch e checkout ----------------------------------------------

    def criar_branch(self, nome: str) -> None:
        atual = self.commit_atual()
        if not atual:
            raise ErroGit("nenhum commit para apontar a branch")
        if refs.ler_ref(self.git, f"refs/heads/{nome}"):
            raise ErroGit(f"branch já existe: {nome}")
        refs.gravar_ref(self.git, f"refs/heads/{nome}", atual)

    def checkout(self, nome: str) -> None:
        sha = refs.resolver(self.git, nome)
        if not sha:
            raise ErroGit(f"branch não existe: {nome}")

        commit = ob.ler_commit(sha, ob.ler_objeto(self.git, sha).dados)
        alvo = self._achatar_tree(commit.tree)

        worktree = {
            str(p.relative_to(self.raiz)): p
            for p in self.raiz.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(self.raiz).parts
        }

        for caminho in sorted(set(worktree) - set(alvo)):
            worktree[caminho].unlink()

        for caminho, blob_sha in alvo.items():
            destino = self.raiz / caminho
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(ob.ler_objeto(self.git, blob_sha).dados)

        (self.git / refs.HEAD).write_text(f"ref: refs/heads/{nome}\n")

        indice = Indice()
        for caminho in alvo:
            indice.entradas[caminho] = EntradaIndice.da_worktree(
                self.raiz, caminho, self.hash_arquivo(self.raiz / caminho)
            )
        indice.gravar(self.caminho_indice)
