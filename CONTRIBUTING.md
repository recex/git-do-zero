# Contribuindo

## A regra que vale mais que todas

**Todo comportamento novo precisa de um teste contra o Git real.**

Não vale comparar a implementação com ela mesma. O `gitdz` já teve dois bugs que passaram em testes de unidade porque o oráculo era o próprio código. O oráculo aqui é o binário do `git`, rodando em subprocesso.

Se o seu PR adiciona `merge`, ele precisa de um teste que faça o merge com o `gitdz` e depois rode `git fsck --strict` e `git log --graph` para conferir.

## Padrão

- Python 3.10+, biblioteca padrão apenas. Nenhuma dependência externa.
- Type hints nas assinaturas públicas.
- Nome de variável e função em português; nome de campo do formato do Git em inglês (`tree`, `parent`, `author`).
- Comentário explica **por que**, não o que. O formato do Git tem decisões estranhas (a barra na ordenação da árvore, o alinhamento em 8 bytes do index) e é isso que merece comentário.
- Nada de `print` dentro da camada de dados. Saída só na CLI.

## Testes

```bash
make test
```

Estrutura:

- `testes/test_objetos.py` — formato de blob, tree e commit, com hashes conhecidos do Git
- `testes/test_indice.py` — DIRC v2: cabeçalho, alinhamento, checksum, corrupção
- `testes/test_interop.py` — o Git real lendo o que o `gitdz` escreveu

Todo teste de interoperabilidade usa `tempfile` e não deixa lixo. Nenhum teste depende de configuração global do Git.

## Antes de abrir PR

```bash
make test
bash demo.sh
```

O demo tem que rodar sem erro e o `git fsck --strict` tem que sair limpo.

## Commits

Português, imperativo, curto:

```
adiciona leitura de packfile
corrige ordenação da árvore para diretórios
remove print da camada de objetos
```

## Licença

Ao contribuir, você concorda que sua contribuição sai sob MIT.
