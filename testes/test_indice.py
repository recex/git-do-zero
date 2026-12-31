"""Testes do index no formato DIRC v2."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from gitdz.indice import EntradaIndice, Indice

SHA = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def entrada(caminho: str, modo: int = 0o100644) -> EntradaIndice:
    return EntradaIndice(caminho=caminho, sha=SHA, modo=modo)


class TestSerializacao(unittest.TestCase):
    def test_cabecalho(self):
        bruto = Indice().serializar()
        self.assertEqual(bruto[:4], b"DIRC")
        self.assertEqual(int.from_bytes(bruto[4:8], "big"), 2)
        self.assertEqual(int.from_bytes(bruto[8:12], "big"), 0)

    def test_ida_e_volta(self):
        indice = Indice()
        for caminho in ["a.txt", "src/main.py", "docs/guia/intro.md"]:
            indice.entradas[caminho] = entrada(caminho)

        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "index"
            indice.gravar(arquivo)
            lido = Indice.ler(arquivo)

        self.assertEqual(sorted(lido.entradas), sorted(indice.entradas))

    def test_entrada_ocupa_multiplo_de_oito(self):
        for tamanho in range(1, 40):
            caminho = "a" * tamanho
            self.assertEqual(len(entrada(caminho).serializar()) % 8, 0, f"tamanho {tamanho}")

    def test_checksum_detecta_corrupcao(self):
        indice = Indice()
        indice.entradas["a.txt"] = entrada("a.txt")

        with tempfile.TemporaryDirectory() as tmp:
            arquivo = Path(tmp) / "index"
            indice.gravar(arquivo)
            bruto = bytearray(arquivo.read_bytes())
            bruto[12] ^= 0xFF  # estraga o primeiro byte da primeira entrada
            arquivo.write_bytes(bytes(bruto))
            with self.assertRaises(ValueError):
                Indice.ler(arquivo)

    def test_checksum_do_arquivo_e_sha1_do_corpo(self):
        indice = Indice()
        indice.entradas["a.txt"] = entrada("a.txt")
        bruto = indice.serializar()
        self.assertEqual(hashlib.sha1(bruto[:-20]).digest(), bruto[-20:])

    def test_index_inexistente_e_vazio(self):
        self.assertEqual(Indice.ler(Path("/caminho/que/nao/existe")).entradas, {})


if __name__ == "__main__":
    unittest.main()
