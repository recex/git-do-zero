"""Referências: onde o repositório guarda 'quem é o commit atual'."""

from __future__ import annotations

from pathlib import Path

HEAD = "HEAD"


def ler_head(raiz_git: Path) -> str:
    """Devolve a referência apontada pelo HEAD, ex.: 'refs/heads/main'."""
    conteudo = (raiz_git / HEAD).read_text().strip()
    if not conteudo.startswith("ref: "):
        raise ValueError("HEAD destacado (detached) não é suportado")
    return conteudo[5:]


def ler_ref(raiz_git: Path, ref: str) -> str | None:
    caminho = raiz_git / ref
    if not caminho.exists():
        return None
    return caminho.read_text().strip() or None


def gravar_ref(raiz_git: Path, ref: str, sha: str) -> None:
    caminho = raiz_git / ref
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(sha + "\n")


def resolver(raiz_git: Path, nome: str) -> str | None:
    """Aceita SHA completo, nome de branch ou HEAD."""
    if nome == HEAD:
        return ler_ref(raiz_git, ler_head(raiz_git))
    if len(nome) == 40 and all(c in "0123456789abcdef" for c in nome):
        return nome
    return ler_ref(raiz_git, f"refs/heads/{nome}")


def listar_branches(raiz_git: Path) -> list[str]:
    pasta = raiz_git / "refs" / "heads"
    if not pasta.exists():
        return []
    return sorted(
        str(p.relative_to(pasta)) for p in pasta.rglob("*") if p.is_file()
    )
