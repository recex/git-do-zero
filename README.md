<p align="center">
  <img src="assets/banner.jpg" alt="git-do-zero — um Git implementado do zero" width="100%">
</p>

# git-do-zero

**Um Git implementado do zero, em Python, sem nenhuma dependência. E a prova de que funciona é o Git de verdade lendo o que ele escreve.**

```console
$ gitdz init
$ gitdz add .
$ gitdz commit -m "primeiro commit, escrito pelo gitdz"

$ git log --oneline
a3056aa primeiro commit, escrito pelo gitdz

$ git fsck --strict
(nenhum erro)

$ git ls-tree -r HEAD
100644 blob e06b473a67fb0b55755bd6436b294aa572081355	a.txt
100755 blob 1a2485251c33a70432394c93fb89330ef214bfc9	run.sh
100644 blob ab8c363245faca89c263033edbe2ae62d24df0ce	src/main.py

$ git status --short
(árvore limpa)
```

Repare no `100755` do `run.sh`. O `gitdz` leu o bit de execução do sistema de arquivos, gravou o modo correto na árvore, e o Git real imprimiu. Esse é o nível de detalhe que este repositório trata.

## Por que isso é difícil

O Git parece mágico até você perceber que ele é só três coisas:

1. **Um banco de objetos endereçado por conteúdo.** Todo arquivo, diretório e commit vira um objeto com nome igual ao SHA-1 do próprio conteúdo. O nome é o endereço.
2. **Um index binário.** Um arquivo chamado `.git/index`, formato DIRC versão 2, com cabeçalho, entradas de tamanho fixo, alinhamento em múltiplos de 8 e um checksum no fim.
3. **Um grafo de commits.** Cada commit aponta para uma árvore e para o commit anterior. Nada mais.

A parte difícil não é a ideia. É o formato. Um byte errado no index e o Git responde `index file corrupt`. Uma ordenação errada na árvore e o SHA não bate com o do Git, mesmo que o conteúdo seja idêntico.

## O que ele faz

| Comando | O que faz |
| --- | --- |
| `gitdz init` | Cria a estrutura de `.git` |
| `gitdz add <caminhos>` | Grava blobs e escreve o index no formato real |
| `gitdz commit -m <msg>` | Monta a árvore, cria o commit e move a ref |
| `gitdz status` | Compara HEAD, index e árvore de trabalho |
| `gitdz log [--oneline]` | Percorre a cadeia de pais |
| `gitdz diff` | Diff unificado entre index e árvore de trabalho |
| `gitdz ls-tree <ref>` | Lista a árvore de um commit |
| `gitdz cat-file <sha>` | Mostra qualquer objeto |
| `gitdz hash-object <arq>` | Calcula o SHA-1 de um blob |
| `gitdz branch [nome]` | Lista ou cria branch |
| `gitdz checkout <nome>` | Troca de branch e reescreve a árvore de trabalho |

## Rodar

```bash
git clone https://github.com/recex/git-do-zero.git
cd git-do-zero
make test     # 23 testes, incluindo 11 de interoperabilidade com o git real
make demo     # cria um repositório e deixa o git de verdade inspecionar
```

Sem instalar nada, direto pelo script:

```bash
python3 gitdz.py init
```

Ou instalando:

```bash
pip install -e .
gitdz init
```

## Como o código está dividido

```
gitdz/objetos.py      blob, tree e commit: serializar, hashear, ler e escrever
gitdz/indice.py       o index DIRC versão 2, byte a byte
gitdz/refs.py         HEAD, refs/heads e resolução de nomes
gitdz/repositorio.py  as operações: add, commit, status, log, checkout, diff
gitdz/cli.py          a interface de linha de comando
```

Cada camada é testável sozinha. A camada de objetos não sabe o que é um index; a de index não sabe o que é um commit.

## Os dois bugs que só o Git de verdade pegou

Esta é a parte mais útil deste README.

Eu tinha testes de unidade passando. Eles comparavam o meu SHA com hashes conhecidos do Git, incluindo o blob vazio:

```
e69de29bb2d1d6434b8b29ae775ad8c2e48c5391
```

Passou. Verde. E o repositório estava quebrado.

**Bug 1.** Eu gravava `zlib.compress(cabecalho)` e esquecia de concatenar os dados. O arquivo do objeto continha só o cabeçalho. O `git fsck` acusou `hash-path mismatch`.

**Bug 2.** A função de hash calculava `sha1(cabecalho)` em vez de `sha1(cabecalho + dados)`. O nome do arquivo era o hash do cabeçalho, não do objeto.

Por que o teste do blob vazio não pegou? Porque, para dados vazios, `cabecalho + dados` é igual a `cabecalho`. O bug se escondeu atrás do caso vazio, que era exatamente o único caso que eu tinha testado contra um valor externo.

A lição: **um teste que compara a implementação com ela mesma não prova nada.** O oráculo tem que ser externo. Aqui o oráculo é o binário do Git, e é por isso que existem 11 testes de interoperabilidade que rodam `git fsck`, `git log`, `git ls-tree`, `git status` e `git cat-file` de verdade, em subprocesso.

O teste mais forte da suíte é este: o Git real faz um `git commit` dentro de um repositório criado pelo `gitdz`. Se o index estivesse errado em um byte, o Git recusaria.

## O que este repositório não faz

Honestidade antes de admiração:

- **Não lê packfiles.** Só objetos soltos (`.git/objects/xx/yyyy`). Um clone real usa packfile e o `gitdz` não abre.
- **Não faz merge, rebase, cherry-pick nem reset.** Não há três vias, não há reescrita de história.
- **Não fala com remote.** Sem `push`, `pull` ou `fetch`.
- **Não tem `.gitignore`.** O `add .` pega tudo que não está em `.git`.
- **HEAD destacado não é suportado.** Só `ref: refs/heads/...`.
- **Só SHA-1.** SHA-256 do Git novo não.
- **Não é rápido.** Não é o objetivo. É legível.

## Roadmap

- [x] init, add, commit, status, log, diff, ls-tree, cat-file, branch, checkout
- [ ] Leitura de packfile
- [ ] Merge de três vias
- [ ] `.gitignore`
- [ ] `reset` e `restore`
- [ ] Objetos anotados: tag e tree diff

## Contribuindo

Leia o [CONTRIBUTING.md](CONTRIBUTING.md). Regra única: **todo comportamento novo precisa de um teste contra o Git real**, não contra a própria implementação.

## Licença

[MIT](LICENSE).

---

<p align="center">
  <strong>Se você já usou <code>git</code> milhares de vezes sem saber o que tem dentro, deixa uma estrela.</strong>
</p>
