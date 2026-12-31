"""Testes do formato de objeto, comparando com hashes conhecidos do Git."""

import unittest

from gitdz import objetos as ob


class TestHash(unittest.TestCase):
    def test_blob_vazio_tem_hash_conhecido(self):
        # Este é o SHA-1 do blob vazio no Git de verdade.
        self.assertEqual(
            ob.calcular_hash(ob.BLOB, b""),
            "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
        )

    def test_blob_hello_tem_hash_conhecido(self):
        # `echo -n hello | git hash-object --stdin`
        self.assertEqual(
            ob.calcular_hash(ob.BLOB, b"hello\n"),
            "ce013625030ba8dba906f756967f9e9ca394464a",
        )

    def test_hash_depende_do_tipo(self):
        dados = b"x"
        self.assertNotEqual(
            ob.calcular_hash(ob.BLOB, dados), ob.calcular_hash(ob.TREE, dados)
        )


class TestTree(unittest.TestCase):
    def test_ordenacao_trata_diretorio_como_se_tivesse_barra(self):
        # Sem a regra da barra, "foo" viria antes de "foo.txt" (prefixo é menor).
        # Com a barra, "foo/" perde para "foo.txt" porque '.' (46) < '/' (47).
        # O Git usa a segunda ordem, e é isso que faz o SHA bater.
        entradas = [
            ob.EntradaTree(ob.MODO_ARQUIVO, "foo.txt", "0" * 40),
            ob.EntradaTree(ob.MODO_DIRETORIO, "foo", "1" * 40),
        ]
        montada = ob.montar_tree(entradas)

        posicao_arquivo = montada.index(b"100644 foo.txt\0")
        posicao_diretorio = montada.index(b"40000 foo\0")
        self.assertLess(posicao_arquivo, posicao_diretorio)

        # a ordenação ingênua por nome põe o diretório primeiro: são ordens diferentes
        self.assertEqual(sorted(["foo.txt", "foo"]), ["foo", "foo.txt"])

    def test_ida_e_volta(self):
        entradas = [
            ob.EntradaTree(ob.MODO_ARQUIVO, "a.txt", "a" * 40),
            ob.EntradaTree(ob.MODO_EXECUTAVEL, "b.sh", "b" * 40),
            ob.EntradaTree(ob.MODO_DIRETORIO, "src", "c" * 40),
        ]
        lidas = ob.ler_tree(ob.montar_tree(entradas))
        self.assertEqual(sorted(lidas, key=lambda e: e.nome), sorted(entradas, key=lambda e: e.nome))


class TestCommit(unittest.TestCase):
    def test_ida_e_volta(self):
        dados = ob.montar_commit(
            tree="a" * 40,
            pais=["b" * 40, "c" * 40],
            autor="Fulano <f@x> 100 +0000",
            committer="Fulano <f@x> 100 +0000",
            mensagem="linha 1\nlinha 2",
        )
        commit = ob.ler_commit("d" * 40, dados)
        self.assertEqual(commit.tree, "a" * 40)
        self.assertEqual(commit.pais, ["b" * 40, "c" * 40])
        self.assertEqual(commit.mensagem, "linha 1\nlinha 2")

    def test_commit_sem_pai(self):
        dados = ob.montar_commit("a" * 40, [], "x <x> 1 +0000", "x <x> 1 +0000", "raiz")
        self.assertEqual(ob.ler_commit("d" * 40, dados).pais, [])


if __name__ == "__main__":
    unittest.main()
