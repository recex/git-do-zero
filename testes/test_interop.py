"""O teste que importa: o Git de verdade consegue ler o que o gitdz escreve.

Se algum byte do formato estiver errado, é aqui que aparece.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from gitdz import objetos as ob
from gitdz.repositorio import Repositorio

TEM_GIT = shutil.which("git") is not None


# Identidade fixa para o git real não reclamar de "Author identity unknown".
AMBIENTE = {
    **os.environ,
    "GIT_AUTHOR_NAME": "Teste",
    "GIT_AUTHOR_EMAIL": "teste@exemplo.com",
    "GIT_COMMITTER_NAME": "Teste",
    "GIT_COMMITTER_EMAIL": "teste@exemplo.com",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_SYSTEM": "/dev/null",
}


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=repo, capture_output=True, text=True, check=False, env=AMBIENTE
    )


@unittest.skipUnless(TEM_GIT, "o binário do git não está disponível")
class TestInteroperabilidade(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)
        self.repo = Repositorio.init(self.raiz)

    def tearDown(self):
        self._tmp.cleanup()

    def _escrever(self, nome: str, conteudo: str) -> None:
        caminho = self.raiz / nome
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(conteudo)

    def test_git_fsck_aceita_todos_os_objetos(self):
        self._escrever("a.txt", "conteudo\n")
        self._escrever("src/main.py", "print(1)\n")
        self.repo.adicionar(["."])
        self.repo.commit("primeiro commit")

        resultado = git(self.raiz, "fsck", "--strict")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertEqual(resultado.stderr.strip(), "")

    def test_git_log_mostra_a_mensagem(self):
        self._escrever("a.txt", "x\n")
        self.repo.adicionar(["."])
        sha = self.repo.commit("mensagem do gitdz")

        resultado = git(self.raiz, "log", "--oneline")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("mensagem do gitdz", resultado.stdout)
        self.assertIn(sha[:7], resultado.stdout)

    def test_git_cat_file_le_o_commit(self):
        self._escrever("a.txt", "x\n")
        self.repo.adicionar(["."])
        self.repo.commit("commit legivel")

        resultado = git(self.raiz, "cat-file", "-p", "HEAD")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("tree ", resultado.stdout)
        self.assertIn("commit legivel", resultado.stdout)

    def test_git_ls_tree_mostra_modos_corretos(self):
        self._escrever("normal.txt", "x\n")
        self._escrever("script.sh", "#!/bin/sh\n")
        (self.raiz / "script.sh").chmod(0o755)
        self.repo.adicionar(["."])
        self.repo.commit("modos")

        resultado = git(self.raiz, "ls-tree", "-r", "HEAD")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertIn("100644 blob", resultado.stdout)
        self.assertIn("100755 blob", resultado.stdout)

    def test_git_status_limpo_depois_do_commit(self):
        self._escrever("a.txt", "x\n")
        self.repo.adicionar(["."])
        self.repo.commit("limpo")

        resultado = git(self.raiz, "status", "--short")
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        self.assertEqual(resultado.stdout.strip(), "")

    def test_git_status_detecta_arquivo_nao_rastreado(self):
        self._escrever("a.txt", "x\n")
        self.repo.adicionar(["."])
        self.repo.commit("base")
        self._escrever("novo.txt", "y\n")

        resultado = git(self.raiz, "status", "--short")
        self.assertIn("novo.txt", resultado.stdout)

    def test_git_consegue_commitar_em_cima_do_gitdz(self):
        """O teste mais forte: o index do gitdz é aceito pelo git real."""
        self._escrever("a.txt", "x\n")
        self.repo.adicionar(["."])
        self.repo.commit("base do gitdz")

        self._escrever("a.txt", "x modificado\n")
        self.assertEqual(git(self.raiz, "add", "a.txt").returncode, 0)

        commit = git(self.raiz, "commit", "-m", "commit feito pelo git real")
        self.assertEqual(commit.returncode, 0, commit.stderr)

        log = git(self.raiz, "log", "--oneline")
        self.assertIn("commit feito pelo git real", log.stdout)
        self.assertIn("base do gitdz", log.stdout)

    def test_historico_de_dois_commits_tem_dois_pais_encadeados(self):
        self._escrever("a.txt", "1\n")
        self.repo.adicionar(["."])
        primeiro = self.repo.commit("um")

        self._escrever("a.txt", "2\n")
        self.repo.adicionar(["."])
        segundo = self.repo.commit("dois")

        historico = self.repo.historico()
        self.assertEqual([c.sha for c in historico], [segundo, primeiro])
        self.assertEqual(historico[0].pais, [primeiro])
        self.assertEqual(historico[1].pais, [])

    def test_arvore_aninhada_sobrevive_ao_git(self):
        self._escrever("a/b/c/d.txt", "fundo\n")
        self._escrever("a/e.txt", "meio\n")
        self.repo.adicionar(["."])
        self.repo.commit("aninhado")

        resultado = git(self.raiz, "ls-tree", "-r", "HEAD", "--name-only")
        self.assertEqual(sorted(resultado.stdout.split()), ["a/b/c/d.txt", "a/e.txt"])

    def test_conteudo_do_blob_e_identico(self):
        texto = "acentuação e emoji 🚀\n"
        self._escrever("a.txt", texto)
        self.repo.adicionar(["."])
        self.repo.commit("conteudo")

        resultado = git(self.raiz, "cat-file", "-p", "HEAD:a.txt")
        self.assertEqual(resultado.stdout, texto)


if __name__ == "__main__":
    unittest.main()
