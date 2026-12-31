# AGENTS.md — git-do-zero

Implementação didática do Git em Python. Se você é um agente trabalhando aqui, leia antes de mexer.

## O princípio

O oráculo é o **binário do git**, não o próprio código. Qualquer mudança no formato de objeto ou no index tem que ser validada rodando `git fsck --strict` num repositório criado pelo `gitdz`.

## Regras

1. **Biblioteca padrão apenas.** Nenhuma dependência externa, nem em teste.
2. **Não simplifique o formato.** Se o Git alinha a entrada do index em 8 bytes, alinhe em 8 bytes. "Funciona no meu teste" não é critério.
3. **Todo comportamento novo tem teste de interoperabilidade** em `testes/test_interop.py`.
4. **Comentário explica por que**, especialmente nas decisões estranhas do formato.
5. **Não invente número no README.** Rode `bash demo.sh` e cole a saída real.
6. **Nada de `print` na camada de dados.** Saída só em `cli.py`.

## Comandos

```bash
make test    # suíte completa
make demo    # prova de interoperabilidade com o git real
```

## Mapa

```
gitdz/objetos.py      blob, tree, commit
gitdz/indice.py       index DIRC v2
gitdz/refs.py         HEAD e refs/heads
gitdz/repositorio.py  operações
gitdz/cli.py          linha de comando
testes/               unitários + interoperabilidade
```
