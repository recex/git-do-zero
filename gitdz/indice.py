"""O index — a staging area — no formato real do Git: DIRC versão 2.

Este é o arquivo que faz o `git status` do Git de verdade funcionar num
repositório criado pelo gitdz. Se o formato estiver errado em um byte, o Git
recusa o index com "index file corrupt".
"""

from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass, field
from pathlib import Path

ASSINATURA = b"DIRC"
VERSAO = 2
TAMANHO_CABECALHO = 12
TAMANHO_ENTRADA_FIXA = 62  # 10 campos de 4 bytes + sha de 20 + flags de 2


@dataclass
class EntradaIndice:
    caminho: str
    sha: str
    modo: int
    tamanho: int = 0
    ctime_s: int = 0
    ctime_ns: int = 0
    mtime_s: int = 0
    mtime_ns: int = 0
    dev: int = 0
    ino: int = 0
    uid: int = 0
    gid: int = 0

    @classmethod
    def da_worktree(cls, raiz: Path, caminho_relativo: str, sha: str) -> "EntradaIndice":
        st = (raiz / caminho_relativo).stat()
        executavel = bool(st.st_mode & 0o111)
        return cls(
            caminho=caminho_relativo,
            sha=sha,
            modo=0o100755 if executavel else 0o100644,
            tamanho=st.st_size,
            ctime_s=int(st.st_ctime),
            ctime_ns=st.st_ctime_ns % 1_000_000_000,
            mtime_s=int(st.st_mtime),
            mtime_ns=st.st_mtime_ns % 1_000_000_000,
            dev=st.st_dev,
            ino=st.st_ino,
            uid=st.st_uid,
            gid=st.st_gid,
        )

    def serializar(self) -> bytes:
        caminho = self.caminho.encode()
        flags = min(len(caminho), 0xFFF)

        fixo = struct.pack(
            ">10I",
            self.ctime_s, self.ctime_ns,
            self.mtime_s, self.mtime_ns,
            self.dev, self.ino, self.modo, self.uid, self.gid, self.tamanho,
        )
        corpo = fixo + bytes.fromhex(self.sha) + struct.pack(">H", flags) + caminho

        # O Git exige que cada entrada ocupe um múltiplo de 8 bytes,
        # contando o terminador nulo.
        resto = len(corpo) % 8
        preenchimento = 8 - resto if resto else 8
        return corpo + b"\0" * preenchimento


@dataclass
class Indice:
    entradas: dict[str, EntradaIndice] = field(default_factory=dict)

    # --- serialização ---------------------------------------------------

    def serializar(self) -> bytes:
        ordenadas = sorted(self.entradas.values(), key=lambda e: e.caminho.encode())
        corpo = ASSINATURA + struct.pack(">II", VERSAO, len(ordenadas))
        corpo += b"".join(e.serializar() for e in ordenadas)
        return corpo + hashlib.sha1(corpo).digest()

    @classmethod
    def ler(cls, caminho: Path) -> "Indice":
        if not caminho.exists():
            return cls()

        bruto = caminho.read_bytes()
        if len(bruto) < TAMANHO_CABECALHO + 20:
            raise ValueError("index truncado")

        corpo, checksum = bruto[:-20], bruto[-20:]
        if hashlib.sha1(corpo).digest() != checksum:
            raise ValueError("index corrompido: checksum não confere")

        assinatura, versao, quantidade = struct.unpack(">4sII", corpo[:TAMANHO_CABECALHO])
        if assinatura != ASSINATURA:
            raise ValueError(f"assinatura inválida: {assinatura!r}")
        if versao != VERSAO:
            raise ValueError(f"versão {versao} do index não suportada")

        indice = cls()
        pos = TAMANHO_CABECALHO
        for _ in range(quantidade):
            campos = struct.unpack(">10I", corpo[pos:pos + 40])
            sha = corpo[pos + 40:pos + 60].hex()
            (flags,) = struct.unpack(">H", corpo[pos + 60:pos + 62])
            tamanho_nome = flags & 0xFFF

            inicio_nome = pos + TAMANHO_ENTRADA_FIXA
            nome = corpo[inicio_nome:inicio_nome + tamanho_nome].decode()

            total = TAMANHO_ENTRADA_FIXA + tamanho_nome
            resto = total % 8
            pos += total + (8 - resto if resto else 8)

            indice.entradas[nome] = EntradaIndice(
                caminho=nome, sha=sha, modo=campos[6], tamanho=campos[9],
                ctime_s=campos[0], ctime_ns=campos[1],
                mtime_s=campos[2], mtime_ns=campos[3],
                dev=campos[4], ino=campos[5], uid=campos[7], gid=campos[8],
            )

        return indice

    def gravar(self, caminho: Path) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_suffix(".lock")
        temporario.write_bytes(self.serializar())
        os.replace(temporario, caminho)
